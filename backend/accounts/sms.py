"""Sending text messages (SMS).

Which way messages go depends on SMS_BACKEND in settings / backend/.env:
  "console"  print the message in the backend's terminal (for development:
             no SMS account needed, no cost)
  "termii"   send it with Termii (https://termii.com), a Nigerian SMS provider
  "memory"   keep it in SENT below (for tests)

Switching provider later means adding one function here.
"""

import logging

import requests
from django.conf import settings

log = logging.getLogger(__name__)

SENT = []  # "memory" backend: [(phone, message), ...]


class SmsError(Exception):
    pass


def international(phone):
    """08031234567 -> 2348031234567 (the format SMS providers want)."""
    return "234" + phone[1:] if phone.startswith("0") else phone.lstrip("+")


def send_sms(phone, message):
    backend = settings.SMS_BACKEND
    if backend == "memory":
        SENT.append((phone, message))
    elif backend == "console":
        # print() so it shows in the runserver terminal even without logging set up
        print(f"\n----- SMS to {phone} -----\n{message}\n--------------------------\n", flush=True)
    elif backend == "termii":
        _send_with_termii(phone, message)
    else:
        raise SmsError(f"Unknown SMS_BACKEND {backend!r}")


def _send_with_termii(phone, message):
    # Termii's "send message" API. "dnd" route: delivers to numbers on the
    # do-not-disturb list too, which matters for codes. The sender ID must be
    # approved in your Termii dashboard first. Check Termii's current docs
    # if this stops working: their base URL can differ per account.
    try:
        res = requests.post(
            f"{settings.TERMII_BASE_URL.rstrip('/')}/api/sms/send",
            json={
                "api_key": settings.TERMII_API_KEY,
                "to": international(phone),
                "from": settings.TERMII_SENDER_ID,
                "sms": message,
                "type": "plain",
                "channel": "dnd",
            },
            timeout=20,
        )
    except requests.RequestException as error:
        raise SmsError("Couldn't reach the SMS service.") from error
    if not res.ok:
        log.warning("Termii refused an SMS: %s %s", res.status_code, res.text[:300])
        raise SmsError("The SMS service didn't accept the message.")
