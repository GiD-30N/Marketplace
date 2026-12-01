"""Try the seller side: a sandbox seller account, no sign-up needed.

Each visitor who taps the button gets their OWN throwaway account and
store (Store.is_demo). So:
  - they can add products, see them on the shop and mark them sold out,
    exactly as a real seller would;
  - nobody else ever sees their store or products (store.models.visible_stores),
    so no visitor can put junk in front of real buyers;
  - nobody can buy from a sandbox store (orders/services.py), and payouts
    are switched off for it (orders/views.py);
  - it's deleted a day later. Old sandboxes are cleared whenever someone
    starts a new one, so no scheduled job is needed.
"""

import uuid
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone

from .areas import AREAS
from .models import Store

LIFETIME = timedelta(hours=24)
AREA = next(a for a in AREAS if a["name"] == "Yaba")


def clear_expired():
    """Delete sandbox accounts older than LIFETIME (their store and products go with them)."""
    cutoff = timezone.now() - LIFETIME
    get_user_model().objects.filter(store__is_demo=True, date_joined__lt=cutoff).delete()


def create_demo_seller():
    """A fresh sandbox account with an empty store. Returns the user."""
    clear_expired()
    code = uuid.uuid4().hex[:8]
    user = get_user_model().objects.create_user(
        username=f"demo-{code}",
        email=f"demo-{code}@sandbox.invalid",  # .invalid: can never receive mail
        password=None,  # no password: the token from this visit is the only way in
        first_name="Demo seller",
    )
    Store.objects.create(
        owner=user,
        name="Your Demo Store",
        slug=f"demo-{code}",
        description="A sandbox store. Only you can see it, and it's deleted after 24 hours.",
        location=f"{AREA['name']}, {AREA['state']}",
        latitude=AREA["lat"],
        longitude=AREA["lng"],
        is_demo=True,
    )
    return user
