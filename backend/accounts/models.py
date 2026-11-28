"""Phone verification codes.

To prove a phone number is theirs, we text a 6-digit code to it and they
type it back. Only a hash of the code is saved (like a password), so
nobody reading the database can use it.
"""

from django.conf import settings
from django.db import models


class PhoneVerification(models.Model):
    CODE_LIFETIME_SECONDS = 10 * 60  # a code works for 10 minutes
    MAX_ATTEMPTS = 5  # then they must ask for a new code

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="phone_verifications"
    )
    phone = models.CharField(max_length=15)  # 08031234567
    code_hash = models.CharField(max_length=128)
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        state = "verified" if self.verified_at else "pending"
        return f"{self.phone} for {self.user} ({state})"
