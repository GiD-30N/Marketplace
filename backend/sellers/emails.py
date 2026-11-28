"""Emails telling applicants the result of their seller application.

Sent after the decision is saved (transaction.on_commit), so nobody gets
"you're approved" for an approval that then failed. If sending fails, the
decision still stands: the error is logged, and the applicant also sees
the result on the /sell page.
"""

import logging

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction

log = logging.getLogger(__name__)


def _send(application, subject, body):
    to = application.user.email
    if not to:
        return
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [to])
    except Exception:  # SMTP down, wrong password...: never undo the decision
        log.exception("Couldn't email %s about seller application %s", to, application.pk)


def _greeting(application):
    first = application.legal_name.split()[0] if application.legal_name else ""
    return f"Hello {first}," if first else "Hello,"


def send_approved(application):
    site = settings.FRONTEND_URL
    body = f"""{_greeting(application)}

Good news: your application to sell on Marketplace as "{application.store_name}" has been approved. Your store is now open.

Next steps:
  1. Add your products, with your own photos: {site}/dashboard/products/new
  2. Check your store as buyers see it: {site}/stores/{application.store.slug}
  3. Keep an eye on orders to send: {site}/dashboard/orders

Remember the seller agreement you signed: honest listings with real photos, and send paid orders promptly.

Welcome aboard,
The Marketplace team
"""
    transaction.on_commit(lambda: _send(application, "Your store is approved", body))


def send_rejected(application):
    site = settings.FRONTEND_URL
    body = f"""{_greeting(application)}

Thank you for applying to sell on Marketplace as "{application.store_name}". We couldn't approve your application this time.

Reason: {application.review_note}

You can fix this and apply again here: {site}/sell

The Marketplace team
"""
    transaction.on_commit(lambda: _send(application, "About your seller application", body))
