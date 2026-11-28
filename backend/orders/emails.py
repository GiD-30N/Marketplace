"""Emails about orders and payouts.

- To the BUYER when an order is sent, and a reminder before the seller is
  paid automatically, so a seller can't mark an order "sent", never ship it,
  and quietly collect the money.
- To the SELLER whenever their payout bank account changes, so a hijacked
  login can't redirect their money without them knowing.

A failed email never breaks anything: it's logged instead.
"""

import logging
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

log = logging.getLogger(__name__)


def _send(to, subject, body):
    if not to:
        return
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [to])
    except Exception:
        log.exception("Couldn't send %r to %s", subject, to)


def _deadline(order):
    days = settings.PAYOUT_AUTO_CONFIRM_DAYS
    when = timezone.localtime((order.dispatched_at or timezone.now()) + timedelta(days=days))
    return when.strftime("%A %d %B")


def send_dispatched(order):
    buyer = order.checkout.buyer
    site = settings.FRONTEND_URL
    _send(buyer.email, f"Your order from {order.store.name} is on its way", f"""Hello {buyer.first_name or ''},

{order.store.name} has sent your order #{order.pk}.

When it arrives:
  1. Check the item is what you ordered.
  2. Only then give the seller or rider your delivery code: {order.delivery_code}
     (also on your orders page: {site}/orders)

If it doesn't arrive, or isn't as described, don't give the code: report a problem on your orders page before {_deadline(order)}. After that date we pay the seller automatically.

How Buyer Protection works: {site}/buyer-protection

The Marketplace team
""")


def send_reminder(order):
    buyer = order.checkout.buyer
    _send(buyer.email, f"Has your order from {order.store.name} arrived?", f"""Hello {buyer.first_name or ''},

{order.store.name} marked your order #{order.pk} as sent.

- If you have it and it's fine: tap "I've received it" on {settings.FRONTEND_URL}/orders (or give the seller your code: {order.delivery_code}).
- If it hasn't arrived, or isn't as described: report a problem there before {_deadline(order)}.

After that date we pay the seller automatically.

The Marketplace team
""")


def send_payout_account_changed(account, was_new):
    owner = account.store.owner
    what = "added" if was_new else "changed"
    _send(owner.email, f"Your payout account was {what}", f"""Hello {owner.first_name or ''},

The bank account your Marketplace earnings are paid into was {what}:

  {account.account_name}
  {account.bank_name} {account.masked_number}

If this was you, there's nothing to do.
If it WASN'T you, change your password now and contact us straight away: someone may be trying to take your earnings.

The Marketplace team
""")
