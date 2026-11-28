"""Our password rule: "not too like your name or email".

This replaces Django's UserAttributeSimilarityValidator, which caused
confusing refusals here:
  - It said "too similar to the username", but people never choose a
    username on this site (we store the email there), so they couldn't
    tell what was wrong.
  - It compares letters in any order, so a password that merely shares
    letters with the email (like "Seun@Lagos1" for adebayo.oluwaseun@...)
    was refused although it isn't really like it.

Our check looks at the letters of the password, in order, and refuses it
only when they're (almost) the person's name or the first part of their
email, e.g. "Adebayo123!" or "Oluwaseun2024" for adebayo.oluwaseun@yahoo.com.
The email's domain ("gmail.com") is ignored: everyone shares it.
"""

import re
from difflib import SequenceMatcher

from django.core.exceptions import ValidationError

MAX_SIMILARITY = 0.75  # 1.0 = the same; lower = stricter
MIN_PIECE = 4  # pieces shorter than this ("ada", "03") are too common to matter


def letters(text):
    return re.sub(r"[^a-z]", "", text.lower())


def pieces(text):
    """"adebayo.oluwaseun" -> ["adebayooluwaseun", "adebayo", "oluwaseun"]"""
    whole = letters(text)
    parts = [letters(p) for p in re.split(r"[^a-zA-Z]+", text)]
    return [p for p in {whole, *parts} if len(p) >= MIN_PIECE]


def too_like(password, value):
    """True if the password's letters are basically `value` (or part of it)."""
    pw = letters(password)
    if len(pw) < MIN_PIECE:
        return False  # mostly numbers/symbols; other rules handle those
    for piece in pieces(value):
        # "adebayo" from "Adebayo123!" is all inside "adebayooluwaseun"
        if pw in piece:
            return True
        # Nearly the same, in the same order ("oluwaseunn", "adebay0")
        if SequenceMatcher(a=pw, b=piece).ratio() >= MAX_SIMILARITY:
            return True
    return False


class NotLikeNameOrEmail:
    """Used in AUTH_PASSWORD_VALIDATORS (settings.py)."""

    def validate(self, password, user=None):
        if user is None:
            return
        email_start = (user.email or user.username or "").split("@")[0]
        if too_like(password, email_start):
            raise ValidationError(
                "Your password is too like your email. Pick something people couldn't guess from it.",
                code="password_too_similar",
            )
        if too_like(password, f"{user.first_name} {user.last_name}"):
            raise ValidationError(
                "Your password is too like your name. Pick something people couldn't guess from it.",
                code="password_too_similar",
            )

    def get_help_text(self):
        return "Your password can't be too like your name or email."
