"""Approving or rejecting a seller application (used by the admin panel)."""

from django.db import transaction
from django.utils import timezone

from store.models import Store
from store.serializers import unique_slug

from . import emails
from .models import SellerApplication


def public_position(lat, lng):
    """Buyers see the store about 1 km from its real spot (2 decimal places),
    enough for "2.4 km away", without publishing a home seller's door."""
    return round(lat, 2), round(lng, 2)


@transaction.atomic
def approve(application, reviewer, note=""):
    application = SellerApplication.objects.select_for_update().get(pk=application.pk)
    if application.status == SellerApplication.APPROVED:
        return application
    if Store.objects.filter(owner=application.user).exists():
        raise ValueError("This person already has a store.")
    lat, lng = public_position(application.latitude, application.longitude)
    store = Store.objects.create(
        owner=application.user,
        name=application.store_name,
        slug=unique_slug(application.store_name),
        description=application.description,
        location=application.area,
        latitude=lat,
        longitude=lng,
    )
    application.status = SellerApplication.APPROVED
    application.store = store
    application.review_note = note
    application.reviewed_by = reviewer
    application.reviewed_at = timezone.now()
    application.save()
    emails.send_approved(application)
    return application


def reject(application, reviewer, note):
    if not note.strip():
        raise ValueError("Say why, so the applicant knows what to fix.")
    application.status = SellerApplication.REJECTED
    application.review_note = note.strip()
    application.reviewed_by = reviewer
    application.reviewed_at = timezone.now()
    application.save()
    emails.send_rejected(application)
    return application
