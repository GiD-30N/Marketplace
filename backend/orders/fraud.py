"""Protecting buyers, sellers and the platform from cheating.

Buyer tricks, and what stops them:
  "It never arrived" (but it did)   -> the DELIVERY CODE: the seller enters the code
                                       the buyer gave them at handover. After that the
                                       order is delivered and can't be reported.
  Confirm, then complain for a refund -> no reports once an order is delivered
                                       (that's a support conversation, with evidence).
  Card chargeback after receiving    -> Paystack's dispute webhook freezes unpaid
                                       payouts; the code + timestamps are evidence.
  Reporting problems again and again -> staff see the buyer's report history.

Seller tricks:
  Mark "sent", never ship, wait for the automatic 7-day release
                                     -> the buyer is emailed when it's sent and reminded
                                       before the deadline, so they can report it.
  Buy from yourself to earn trust    -> self-dealing check: orders whose delivery phone
                                       is one of the seller's verified phones are flagged
                                       and don't count towards trust or sold counts.
  Hijacked login changes the bank    -> the account must match the verified name, and the
                                       seller is emailed on every change (emails.py).
"""

import secrets

from django.db import transaction
from django.utils import timezone

from accounts.models import PhoneVerification
from sellers.models import SellerApplication

from .models import Order
from .payouts import release_payout

MAX_CODE_ATTEMPTS = 5


def new_delivery_code():
    return f"{secrets.randbelow(10**6):06d}"


class CodeProblem(Exception):
    """A message for the seller entering the code."""


def confirm_with_code(order, code):
    """The seller enters the buyer's delivery code. Returns the order (delivered + paid).

    Note: problems are raised AFTER the database transaction ends. Raising
    inside it would undo the saved count of wrong tries, and the lockout
    would never kick in (a seller could guess codes forever)."""
    problem = None
    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=order.pk)
        if order.status not in (Order.PAID, Order.DISPATCHED):
            problem = f"This order is {order.get_status_display().lower()}."
        elif order.problem_reported_at:
            problem = "The buyer reported a problem with this order. Our team will contact you."
        elif order.delivery_code_attempts >= MAX_CODE_ATTEMPTS:
            problem = "Too many wrong codes. Ask the buyer to tap \"I've received it\" in their orders."
        elif not order.delivery_code or not secrets.compare_digest(code.strip(), order.delivery_code):
            order.delivery_code_attempts += 1
            order.save(update_fields=["delivery_code_attempts"])  # kept, because we don't raise here
            left = MAX_CODE_ATTEMPTS - order.delivery_code_attempts
            problem = (
                f"That's not the buyer's code. {left} {'try' if left == 1 else 'tries'} left."
                if left else "That's not the buyer's code. No tries left: ask the buyer to confirm in the app."
            )
        else:
            order.status = Order.DELIVERED
            order.delivered_with_code = True
            order.save(update_fields=["status", "delivered_with_code", "updated_at"])
    if problem:
        raise CodeProblem(problem)
    return release_payout(order)


def seller_phones(store):
    """Every phone number we know belongs to the seller."""
    phones = set(
        PhoneVerification.objects.filter(user=store.owner, verified_at__isnull=False)
        .values_list("phone", flat=True)
    )
    phones |= set(SellerApplication.objects.filter(store=store).values_list("phone", flat=True))
    return phones


def flag_self_dealing(order):
    """At checkout: is the seller probably buying from themselves?"""
    checkout = order.checkout
    buyer_phones = {checkout.delivery_phone} | set(
        PhoneVerification.objects.filter(user=checkout.buyer, verified_at__isnull=False)
        .values_list("phone", flat=True)
    )
    shared = buyer_phones & seller_phones(order.store)
    if shared:
        order.suspicious = True
        order.suspicious_reason = f"Buyer's phone {sorted(shared)[0]} is one of the seller's verified phones."
        order.save(update_fields=["suspicious", "suspicious_reason"])


def card_disputed(reference):
    """Paystack says the buyer disputed the card payment (chargeback)."""
    from .models import Checkout

    checkout = Checkout.objects.filter(reference=reference).first()
    if checkout is None:
        return
    now = timezone.now()
    checkout.card_dispute_at = now
    checkout.save(update_fields=["card_dispute_at"])
    for order in checkout.orders.exclude(payout_status__in=[Order.PAID_OUT, Order.PROCESSING]):
        order.problem_reported_at = order.problem_reported_at or now
        order.problem_note = (order.problem_note + "\n" if order.problem_note else "") + \
            "The buyer disputed the card payment with their bank (chargeback)."
        order.save(update_fields=["problem_reported_at", "problem_note", "updated_at"])


def buyer_history(buyer):
    """For staff: how often has this buyer reported problems?"""
    orders = Order.objects.filter(checkout__buyer=buyer).exclude(status=Order.AWAITING_PAYMENT)
    return {
        "orders": orders.count(),
        "problems": orders.filter(problem_reported_at__isnull=False).count(),
        "card_disputes": orders.filter(checkout__card_dispute_at__isnull=False).values("checkout").distinct().count(),
    }
