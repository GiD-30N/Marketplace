"""Talking to Paystack (https://paystack.com/docs/api/).

We use three things:
  1. initialize(): "a buyer wants to pay ₦X". Paystack replies with a link
     to its payment page. The buyer pays there (card, bank transfer, USSD),
     so card details never touch our site.
  2. verify(): "did payment <reference> really succeed, and for how much?"
     We always ask Paystack directly before marking anything as paid.
     A buyer coming back to our site with "?reference=..." proves nothing.
  3. valid_webhook_signature(): Paystack also messages our server when a
     payment succeeds (a "webhook"). The message is signed with our secret
     key, so we can tell it really came from Paystack.

Keys come from backend/.env (see README). Test keys (sk_test_...) move no
real money; Paystack's test cards are listed in its docs.
"""

import hashlib
import os
import hmac

import requests
from django.conf import settings

# PAYSTACK_API_BASE points the site at a stand-in Paystack (for end-to-end tests).
API = os.environ.get("PAYSTACK_API_BASE", "https://api.paystack.co").rstrip("/")


class PaystackError(Exception):
    """Paystack said no, or couldn't be reached."""


def configured():
    return bool(settings.PAYSTACK_SECRET_KEY)


def _headers():
    return {"Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}"}


def _call(method, path, refused="Paystack refused the request.", **kwargs):
    """One Paystack API call. Returns its "data", or raises PaystackError."""
    try:
        res = requests.request(method, f"{API}{path}", headers=_headers(), timeout=20, **kwargs)
        body = res.json()
    except (requests.RequestException, ValueError) as error:
        raise PaystackError("Couldn't reach Paystack.") from error
    if not res.ok or not body.get("status"):
        raise PaystackError(body.get("message") or refused)
    return body["data"]


def initialize(*, email, amount_naira, reference, callback_url, metadata=None):
    """Start a payment. Returns the Paystack payment page URL.
    The whole amount comes to our Paystack balance; sellers are paid from
    there once the buyer confirms delivery (see transfer() and payouts.py)."""
    payload = {
        "email": email,
        "amount": amount_naira * 100,  # Paystack counts in kobo
        "currency": "NGN",
        "reference": reference,
        "callback_url": callback_url,
        "metadata": metadata or {},
    }
    data = _call("POST", "/transaction/initialize", refused="Paystack refused the payment.", json=payload)
    return data["authorization_url"]


# ---- Sellers' bank accounts (payouts) ----

def list_banks():
    """Nigerian banks: [{"name": "Access Bank", "code": "044"}, ...] (cached for a day)."""
    from django.core.cache import cache

    banks = cache.get("paystack_banks")
    if banks is None:
        data = _call("GET", "/bank", params={"country": "nigeria", "currency": "NGN", "perPage": 200})
        banks = sorted(
            ({"name": b["name"], "code": b["code"]} for b in data if b.get("active", True)),
            key=lambda b: b["name"].lower(),
        )
        cache.set("paystack_banks", banks, 24 * 60 * 60)
    return banks


def resolve_account(account_number, bank_code):
    """The name on a bank account, as the bank has it: "ADAEZE NKEM OKAFOR"."""
    data = _call(
        "GET", "/bank/resolve", refused="We couldn't find that account. Check the number and bank.",
        params={"account_number": account_number, "bank_code": bank_code},
    )
    return data["account_name"]


def create_recipient(*, name, account_number, bank_code):
    """Register a seller's bank account with Paystack, so we can send money
    to it. Returns its code: "RCP_xxxxxxxx"."""
    data = _call(
        "POST", "/transferrecipient", refused="Paystack couldn't add that bank account.",
        json={
            "type": "nuban",
            "name": name[:100],
            "account_number": account_number,
            "bank_code": bank_code,
            "currency": "NGN",
        },
    )
    return data["recipient_code"]


def transfer(*, amount_naira, recipient_code, reference, reason):
    """Send money from our Paystack balance to a seller's bank account.
    `reference` is ours and unique per payout: Paystack refuses a second
    transfer with the same reference, so a payout can never be sent twice.
    Returns {"status": "success" | "pending" | "otp" | ..., "transfer_code": ...}.
    The final result also arrives by webhook (transfer.success / .failed)."""
    return _call(
        "POST", "/transfer", refused="Paystack refused the transfer.",
        json={
            "source": "balance",
            "amount": amount_naira * 100,  # kobo
            "recipient": recipient_code,
            "reference": reference,
            "reason": reason[:100],
        },
    )


def verify(reference):
    """Ask Paystack about a payment. Returns its details:
    {"status": "success" | "failed" | "abandoned" | ..., "amount": kobo, "currency": "NGN", ...}"""
    try:
        res = requests.get(f"{API}/transaction/verify/{reference}", headers=_headers(), timeout=20)
        body = res.json()
    except (requests.RequestException, ValueError) as error:
        raise PaystackError("Couldn't reach Paystack.") from error
    if not res.ok or not body.get("status"):
        raise PaystackError(body.get("message") or "Paystack couldn't find that payment.")
    return body["data"]


def valid_webhook_signature(raw_body, signature):
    """True if the webhook message was signed with our secret key.
    Paystack signs the exact bytes it sent, with HMAC-SHA512."""
    if not signature or not configured():
        return False
    expected = hmac.new(
        settings.PAYSTACK_SECRET_KEY.encode(), raw_body, hashlib.sha512
    ).hexdigest()
    return hmac.compare_digest(expected, signature)
