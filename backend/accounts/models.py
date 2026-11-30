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


class Profile(models.Model):
    """Extra details about a user that Django's User doesn't have.
    Made the first time it's needed (profile_for), so older accounts work too."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    # Their Google profile picture (updated each Google sign-in). Empty = the
    # site shows a placeholder.
    avatar_url = models.URLField(max_length=500, blank=True)

    # Saved delivery details, filled in at checkout (Settings -> Delivery address)
    delivery_name = models.CharField(max_length=150, blank=True)
    delivery_phone = models.CharField(max_length=20, blank=True)  # 08031234567
    delivery_area = models.CharField(max_length=100, blank=True)  # an area name, e.g. "Yaba"
    delivery_address = models.CharField(max_length=300, blank=True)

    def __str__(self):
        return f"Profile of {self.user}"


def profile_for(user):
    try:
        return user.profile  # loaded once, then remembered on the user
    except Profile.DoesNotExist:
        return Profile.objects.get_or_create(user=user)[0]


class SupportCase(models.Model):
    """A message to the support team ("Help & support" -> Report a case).
    The team answers in the admin panel; the buyer sees the reply on the site."""

    TOPICS = [
        ("order", "An order"),
        ("payment", "A payment or refund"),
        ("account", "My account"),
        ("selling", "Selling on Marketplace"),
        ("other", "Something else"),
    ]
    OPEN, ANSWERED, CLOSED = "open", "answered", "closed"
    STATUSES = [(OPEN, "Open"), (ANSWERED, "Answered"), (CLOSED, "Closed")]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="support_cases"
    )
    topic = models.CharField(max_length=20, choices=TOPICS)
    # Optional: the order it's about (only one of the user's own)
    order = models.ForeignKey(
        "orders.Order", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="support_cases",
    )
    message = models.TextField(max_length=2000)
    status = models.CharField(max_length=10, choices=STATUSES, default=OPEN)
    reply = models.TextField(blank=True, help_text="Shown to the user on the Help & support page.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Case #{self.id}: {self.get_topic_display()} ({self.get_status_display()})"
