"""Applications to become a seller.

Nobody opens a store straight away. They apply (SellerApplication), a
reviewer checks it in the admin panel, and only approval creates the Store.

    pending  -> approved   (a Store is created, they can start selling)
             -> rejected   (they see the reason and can apply again)

Identity documents are sensitive personal data (NDPA 2023). They are
saved in a PRIVATE folder (PRIVATE_UPLOADS_ROOT, never served at /media/),
and only staff can open them, through the admin panel (see admin.py).
"""

import os
import uuid

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models

from store.models import Category, Store


class PrivateStorage(FileSystemStorage):
    """Files saved here have no public address. Reads the folder from
    settings each time (instead of once), so tests can use a temp folder."""

    def __init__(self):
        super().__init__(base_url=None)

    @property
    def base_location(self):
        return settings.PRIVATE_UPLOADS_ROOT

    @property
    def location(self):
        return os.path.abspath(self.base_location)

    def url(self, name):
        raise ValueError("Private files have no public URL. Open them through the admin panel.")


def private_storage():
    # On the live site (CLOUDINARY_URL set) the files go to Cloudinary as
    # private files instead, since the server's own disk is wiped on restart.
    if settings.CLOUDINARY_URL:
        from store.storage import CloudinaryStorage

        return CloudinaryStorage(private=True)
    return PrivateStorage()


def document_path(application, filename):
    # A random name: nothing about the person is in the file name.
    return f"seller-applications/{application.user_id}/{uuid.uuid4().hex}.jpg"


class SellerApplication(models.Model):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    STATUSES = [(PENDING, "In review"), (APPROVED, "Approved"), (REJECTED, "Not approved")]

    INDIVIDUAL = "individual"
    REGISTERED = "registered"
    BUSINESS_TYPES = [(INDIVIDUAL, "Individual / sole trader"), (REGISTERED, "Registered business (CAC)")]

    ID_TYPES = [
        ("nin", "National ID (NIN slip or card)"),
        ("drivers_licence", "Driver's licence"),
        ("voters_card", "Voter's card"),
        ("passport", "International passport"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="seller_applications"
    )
    status = models.CharField(max_length=10, choices=STATUSES, default=PENDING)

    # 1. The business
    store_name = models.CharField(max_length=100)
    description = models.TextField(max_length=1000)
    main_category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True)
    business_type = models.CharField(max_length=12, choices=BUSINESS_TYPES)
    cac_number = models.CharField("CAC number", max_length=20, blank=True)

    # 2. Where they are. The area is public on the store; the rest is for reviewers only.
    area = models.CharField(max_length=100)  # "Yaba, Lagos"
    latitude = models.FloatField()  # exact (GPS) if they shared it, else the area's centre
    longitude = models.FloatField()
    location_accuracy_m = models.PositiveIntegerField(null=True, blank=True)  # GPS only
    street_address = models.CharField(max_length=300)

    # 3. Who they are
    legal_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=15)
    id_type = models.CharField("ID type", max_length=20, choices=ID_TYPES)
    id_number = models.CharField("ID number", max_length=30)
    id_photo = models.FileField("ID photo", storage=private_storage, upload_to=document_path)
    selfie = models.FileField(storage=private_storage, upload_to=document_path)
    # The instruction shown with the camera, e.g. "Hold up 3 fingers".
    # The reviewer checks the selfie follows it: a stolen photo won't.
    selfie_challenge = models.CharField(max_length=100)

    # 4. The agreement
    terms_version = models.CharField(max_length=40)
    signature = models.CharField(max_length=150)  # their full name, typed
    agreed_at = models.DateTimeField()
    agreed_from_ip = models.GenericIPAddressField(null=True, blank=True)

    # Review
    review_note = models.TextField(
        blank=True, help_text="Shown to the applicant. Required when not approving."
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    store = models.OneToOneField(Store, on_delete=models.SET_NULL, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.store_name} by {self.legal_name} ({self.get_status_display()})"
