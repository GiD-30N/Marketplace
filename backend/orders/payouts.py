"""Paying sellers: commission, holding the money, and releasing it.

The buyer's whole payment lands in our Paystack balance. Each seller's
share is HELD until the buyer confirms they received the order, then sent
to the seller's bank with a Paystack Transfer:

    buyer pays ─> HELD ──(buyer: "I've received it")────────────┐
                   │ ──(7 days after "sent", buyer silent)──────┤─> release_payout()
                   │ ──(buyer reports a problem: stays HELD,      │     ├─ transfer ok  -> PAID_OUT
                   │    staff decide in the admin)               │     ├─ pending      -> PROCESSING
                   └──(seller cancels)─> NO_PAYOUT (refund buyer)│     ├─ no account   -> NEEDS_ACCOUNT
                                                                  │     └─ error        -> FAILED (retried)

    Buyer pays ₦19,000
    ├── Ada's order  ₦15,000 -> commission 5% = ₦750 -> Ada gets ₦14,250
    └── Tobi's order ₦4,000  -> commission 5% = ₦200 -> Tobi gets ₦3,800
    We keep ₦950 (minus Paystack's fees).

release_payout() is safe to run twice: it only acts on a delivered order
whose payout hasn't been sent, and Paystack refuses a repeated transfer
reference, so a seller can never be paid twice.
"""

import logging
import re
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from sellers.models import SellerApplication

from . import paystack
from .models import Order, PayoutAccount

log = logging.getLogger(__name__)


def commission_for(subtotal):
    """Naira the platform keeps from an order (rounded to the nearest naira)."""
    return round(subtotal * settings.PLATFORM_COMMISSION_PERCENT / 100)


def set_amounts(orders):
    """At checkout: work out each order's commission and the seller's share."""
    for order in orders:
        order.commission = commission_for(order.subtotal)
        order.seller_amount = order.subtotal - order.commission
        order.save(update_fields=["commission", "seller_amount"])


# ---- Releasing held money ----

def release_payout(order):
    """Send a delivered order's money to the seller, if it's due. Returns the order."""
    with transaction.atomic():
        order = Order.objects.select_for_update().select_related("store").get(pk=order.pk)
        due = order.status == Order.DELIVERED and order.payout_status in (
            Order.HELD, Order.FAILED, Order.NEEDS_ACCOUNT,
        )
        if not due or order.problem_reported_at:
            return order  # not due, already sent, or paused because of a problem
        if order.seller_amount == 0:
            order.payout_status, order.paid_out_at = Order.PAID_OUT, timezone.now()
            order.save(update_fields=["payout_status", "paid_out_at"])
            return order
        account = PayoutAccount.objects.filter(store=order.store).first()
        if account is None:
            order.payout_status = Order.NEEDS_ACCOUNT
            order.save(update_fields=["payout_status"])
            return order
        # Mark it first, so a second caller can't start another transfer.
        order.payout_status = Order.PROCESSING
        order.transfer_reference = f"payout_{order.pk}"  # one per order, forever
        order.save(update_fields=["payout_status", "transfer_reference"])

    try:
        result = paystack.transfer(
            amount_naira=order.seller_amount,
            recipient_code=account.recipient_code,
            reference=order.transfer_reference,
            reason=f"Marketplace order #{order.pk}",
        )
    except paystack.PaystackError as error:
        log.warning("Payout for order %s failed: %s", order.pk, error)
        order.payout_status, order.payout_note = Order.FAILED, str(error)[:300]
        order.save(update_fields=["payout_status", "payout_note"])
        return order

    if result.get("status") == "success":
        order.payout_status, order.paid_out_at = Order.PAID_OUT, timezone.now()
        order.payout_note = ""
        order.save(update_fields=["payout_status", "paid_out_at", "payout_note"])
    # "pending" / "otp" / "processing": stays PROCESSING; the webhook finishes it.
    return order


def transfer_finished(reference, succeeded, reason=""):
    """Paystack's webhook told us how a transfer ended."""
    order = Order.objects.filter(transfer_reference=reference).first()
    if order is None or order.payout_status == Order.PAID_OUT:
        return
    if succeeded:
        order.payout_status, order.paid_out_at, order.payout_note = Order.PAID_OUT, timezone.now(), ""
    else:
        order.payout_status, order.payout_note = Order.FAILED, (reason or "Transfer failed")[:300]
    order.save(update_fields=["payout_status", "paid_out_at", "payout_note"])


def auto_confirm_and_release(now=None):
    """Run daily (python manage.py release_payouts).
    1. Orders sent PAYOUT_AUTO_CONFIRM_DAYS ago whose buyer never confirmed
       or complained count as received.
    2. Pays every delivered order that's due (including retries of failed
       transfers and sellers who have since added a payout account).
    Returns (auto_confirmed, released) counts."""
    from .emails import send_reminder

    now = now or timezone.now()
    cutoff = now - timedelta(days=settings.PAYOUT_AUTO_CONFIRM_DAYS)
    remind_from = now - timedelta(days=max(settings.PAYOUT_AUTO_CONFIRM_DAYS - 2, 0))
    for order in Order.objects.filter(
        status=Order.DISPATCHED, dispatched_at__lte=remind_from, dispatched_at__gt=cutoff,
        buyer_reminded_at__isnull=True, problem_reported_at__isnull=True,
    ).select_related("checkout__buyer", "store"):
        send_reminder(order)
        Order.objects.filter(pk=order.pk).update(buyer_reminded_at=now)
    confirmed = Order.objects.filter(
        status=Order.DISPATCHED, dispatched_at__lte=cutoff, problem_reported_at__isnull=True
    ).update(status=Order.DELIVERED, updated_at=now)

    released = 0
    due = Order.objects.filter(
        status=Order.DELIVERED,
        payout_status__in=[Order.HELD, Order.FAILED, Order.NEEDS_ACCOUNT],
        problem_reported_at__isnull=True,
    )
    for order in due:
        if release_payout(order).payout_status in (Order.PAID_OUT, Order.PROCESSING):
            released += 1
    return confirmed, released


# ---- Checking a seller's bank account ----

def _words(name):
    return {w for w in re.sub(r"[^a-z ]", " ", name.lower()).split() if len(w) > 1}


def names_match(account_name, legal_name):
    """True if the bank account is in this person's name.
    Banks write names in any order and sometimes add a middle name, so we
    need at least two of the person's names (or all, if they gave one) to
    appear in the account name."""
    person = _words(legal_name)
    on_account = _words(account_name)
    if not person:
        return False
    return len(person & on_account) >= min(2, len(person))


def verified_owner(store):
    """The seller's verified legal name and whether they're a registered business."""
    application = (
        SellerApplication.objects.filter(store=store, status=SellerApplication.APPROVED).first()
    )
    if application:
        return application.legal_name, application.business_type == SellerApplication.REGISTERED
    # Stores made before applications existed (or by staff): use the account name.
    owner = store.owner
    return f"{owner.first_name} {owner.last_name}".strip(), False


class PayoutAccountProblem(Exception):
    """A message to show the seller."""


def check_account(store, bank_code, account_number):
    """Look the account up with the bank. Returns (account_name, name_matches).
    Raises PayoutAccountProblem for an individual whose name doesn't match."""
    if not re.fullmatch(r"\d{10}", account_number or ""):
        raise PayoutAccountProblem("A Nigerian account number (NUBAN) is 10 digits.")
    try:
        account_name = paystack.resolve_account(account_number, bank_code)
    except paystack.PaystackError as error:
        raise PayoutAccountProblem(str(error))

    legal_name, is_business = verified_owner(store)
    matches = names_match(account_name, legal_name)
    if not matches and not is_business:
        raise PayoutAccountProblem(
            f"This account is in the name {account_name}, but your verified name is {legal_name}. "
            "Use an account in your own name."
        )
    return account_name, matches


def save_payout_account(store, bank_code, account_number):
    """Check the account, register it with Paystack as a transfer recipient,
    save it, and pay out anything that was waiting for an account."""
    banks = {b["code"]: b["name"] for b in paystack.list_banks()}
    if bank_code not in banks:
        raise PayoutAccountProblem("Pick your bank from the list.")
    account_name, matches = check_account(store, bank_code, account_number)
    try:
        code = paystack.create_recipient(name=account_name, account_number=account_number, bank_code=bank_code)
    except paystack.PaystackError as error:
        raise PayoutAccountProblem(f"Paystack couldn't set up your payouts: {error}")

    account, created = PayoutAccount.objects.update_or_create(
        store=store,
        defaults={
            "bank_code": bank_code,
            "bank_name": banks[bank_code],
            "account_number": account_number,
            "account_name": account_name,
            "name_matches": matches,
            "recipient_code": code,
        },
    )
    from .emails import send_payout_account_changed

    send_payout_account_changed(account, was_new=created)  # warns them if it wasn't them
    for order in Order.objects.filter(store=store, payout_status=Order.NEEDS_ACCOUNT):
        release_payout(order)
    return account
