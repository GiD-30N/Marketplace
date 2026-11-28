"""Phone verification: send a code, check a code.

    send_code(user, "08031234567")      -> texts a 6-digit code
    check_code(user, "08031234567", "482913")  -> True once it matches
    is_verified(user, "08031234567")    -> has this user proved this number?
"""

import secrets
from datetime import timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.utils import timezone

from .models import PhoneVerification
from .sms import send_sms

RESEND_AFTER_SECONDS = 60
MAX_SENDS_PER_DAY = 10  # per account: each text costs money


class PhoneError(Exception):
    """A problem to show the person, e.g. "Wait a minute before asking again"."""


def send_code(user, phone):
    now = timezone.now()
    recent = PhoneVerification.objects.filter(user=user)
    last = recent.first()
    if last and (now - last.created_at).total_seconds() < RESEND_AFTER_SECONDS:
        wait = RESEND_AFTER_SECONDS - int((now - last.created_at).total_seconds())
        raise PhoneError(f"Please wait {wait} seconds before asking for another code.")
    if recent.filter(created_at__gte=now - timedelta(days=1)).count() >= MAX_SENDS_PER_DAY:
        raise PhoneError("Too many codes today. Please try again tomorrow.")

    code = f"{secrets.randbelow(10**6):06d}"  # 000000-999999, unguessable
    PhoneVerification.objects.create(user=user, phone=phone, code_hash=make_password(code))
    send_sms(
        phone,
        f"Your Marketplace code is {code}. It expires in 10 minutes. "
        "Never share it: we will never call to ask for it.",
    )
    return code  # only so development mode can show it; never send it to a live site's browser


def check_code(user, phone, code):
    attempt = PhoneVerification.objects.filter(user=user, phone=phone, verified_at__isnull=True).first()
    if attempt is None:
        raise PhoneError("Ask for a code first.")
    age = (timezone.now() - attempt.created_at).total_seconds()
    if age > PhoneVerification.CODE_LIFETIME_SECONDS:
        raise PhoneError("That code has expired. Ask for a new one.")
    if attempt.attempts >= PhoneVerification.MAX_ATTEMPTS:
        raise PhoneError("Too many wrong tries. Ask for a new code.")

    attempt.attempts += 1
    if not check_password(code.strip(), attempt.code_hash):
        attempt.save(update_fields=["attempts"])
        left = PhoneVerification.MAX_ATTEMPTS - attempt.attempts
        raise PhoneError(f"That code isn't right. {left} {'try' if left == 1 else 'tries'} left." if left
                         else "That code isn't right. Ask for a new code.")
    attempt.verified_at = timezone.now()
    attempt.save(update_fields=["attempts", "verified_at"])
    return True


def is_verified(user, phone):
    return PhoneVerification.objects.filter(user=user, phone=phone, verified_at__isnull=False).exists()
