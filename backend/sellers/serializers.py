"""Checking a seller application before it's saved."""

import re

from django.core.files.base import ContentFile
from django.utils.text import slugify
from rest_framework import serializers

from accounts.phone import is_verified
from orders.serializers import NG_PHONE
from store.areas import AREAS
from store.models import Category
from store.photos import clean_jpeg

from .models import SellerApplication
from .terms import TERMS_VERSION

# 2 MB each: the ID photo and selfie arrive in one request, and Vercel
# refuses requests over 4.5 MB. Browser-shrunk photos are well under this.
MAX_PHOTO_BYTES = 2 * 1024 * 1024

# Roughly Nigeria's borders, to catch a wrong or faked GPS position.
NIGERIA_LAT = (4.0, 14.0)
NIGERIA_LNG = (2.6, 14.7)


def squash(text):
    """"  Ada  N. Okafor " -> "ada n okafor" (for comparing names)"""
    return " ".join(re.sub(r"[^a-z\s]", " ", text.lower()).split())


class JpegPhotoField(serializers.FileField):
    """An uploaded photo: must be a real JPEG under 2 MB. Hidden data
    (EXIF, GPS) is removed before it's saved."""

    def to_internal_value(self, data):
        upload = super().to_internal_value(data)
        if upload.size > MAX_PHOTO_BYTES:
            raise serializers.ValidationError("That photo is too large (over 2 MB).")
        try:
            cleaned = clean_jpeg(upload.read())
        except ValueError as error:
            raise serializers.ValidationError(str(error))
        return ContentFile(cleaned, name="photo.jpg")


class ApplySerializer(serializers.ModelSerializer):
    id_photo = JpegPhotoField()
    selfie = JpegPhotoField()
    latitude = serializers.FloatField(required=False, allow_null=True)
    longitude = serializers.FloatField(required=False, allow_null=True)
    location_accuracy_m = serializers.IntegerField(required=False, allow_null=True, min_value=0)
    main_category = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(), required=False, allow_null=True
    )
    # Ticked boxes on the agreement step
    agree_terms = serializers.BooleanField(write_only=True)
    is_adult = serializers.BooleanField(write_only=True)

    class Meta:
        model = SellerApplication
        fields = [
            "store_name", "description", "main_category", "business_type", "cac_number",
            "area", "latitude", "longitude", "location_accuracy_m", "street_address",
            "legal_name", "phone", "id_type", "id_number", "id_photo", "selfie", "selfie_challenge",
            "terms_version", "signature", "agree_terms", "is_adult",
        ]

    # ---- one field at a time ----

    def validate_store_name(self, name):
        name = name.strip()
        if not slugify(name):
            raise serializers.ValidationError("Use at least one letter or number.")
        return name

    def validate_description(self, text):
        text = text.strip()
        if len(text) < 20:
            raise serializers.ValidationError("Tell buyers a bit more about what you sell (at least 20 characters).")
        return text

    def validate_area(self, name):
        for area in AREAS:
            if area["name"].lower() == name.strip().lower():
                self._area = area
                return f"{area['name']}, {area['state']}"
        raise serializers.ValidationError("Pick your area from the list.")

    def validate_street_address(self, address):
        address = address.strip()
        if len(address) < 8:
            raise serializers.ValidationError("Add your full address (number, street, landmark).")
        return address

    def validate_legal_name(self, name):
        name = " ".join(name.split())
        if len(name.split()) < 2:
            raise serializers.ValidationError("Your full legal name, as it is on your ID (first and last name).")
        return name

    def validate_phone(self, phone):
        match = NG_PHONE.match(re.sub(r"[\s\-()]", "", phone))
        if not match:
            raise serializers.ValidationError("Enter a Nigerian phone number, like 0803 123 4567.")
        return "0" + match.group(1)

    def validate_terms_version(self, version):
        if version != TERMS_VERSION:
            raise serializers.ValidationError("The seller agreement has changed. Please read and accept the new one.")
        return version

    def validate_agree_terms(self, agreed):
        if not agreed:
            raise serializers.ValidationError("You need to accept the seller agreement.")
        return agreed

    def validate_is_adult(self, adult):
        if not adult:
            raise serializers.ValidationError("You must be 18 or older to sell.")
        return adult

    # ---- fields that depend on each other ----

    def validate(self, data):
        errors = {}

        if data["business_type"] == SellerApplication.REGISTERED:
            cac = re.sub(r"\s", "", data.get("cac_number", "")).upper()
            if not re.fullmatch(r"(RC|BN|IT)?\d{4,10}", cac):
                errors["cac_number"] = "Enter your CAC number, like RC1234567 or BN1234567."
            data["cac_number"] = cac
        else:
            data["cac_number"] = ""

        id_number = re.sub(r"\s", "", data["id_number"]).upper()
        if data["id_type"] == "nin" and not re.fullmatch(r"\d{11}", id_number):
            errors["id_number"] = "A NIN is 11 digits."
        elif not re.fullmatch(r"[A-Z0-9\-/]{5,30}", id_number):
            errors["id_number"] = "Check the ID number."
        data["id_number"] = id_number

        # The phone must be one this account proved it owns (code by SMS).
        phone = data.get("phone")
        if phone and not is_verified(self.context["request"].user, phone):
            errors["phone"] = "Verify this phone number first: we'll text you a code."

        if squash(data["signature"]) != squash(data.get("legal_name", "")):
            errors["signature"] = "Type your full legal name exactly as above to sign."

        lat, lng = data.get("latitude"), data.get("longitude")
        if lat is not None and lng is not None:
            if not (NIGERIA_LAT[0] <= lat <= NIGERIA_LAT[1] and NIGERIA_LNG[0] <= lng <= NIGERIA_LNG[1]):
                errors["latitude"] = "That location isn't in Nigeria. Try again, or just pick your area."
        else:
            # No GPS: use the centre of their area.
            area = getattr(self, "_area", None)
            if area:
                data["latitude"], data["longitude"] = area["lat"], area["lng"]
            data["location_accuracy_m"] = None

        if errors:
            raise serializers.ValidationError(errors)

        data.pop("agree_terms")
        data.pop("is_adult")
        return data


class ApplicationStatusSerializer(serializers.ModelSerializer):
    """What applicants see about their own application. Nothing sensitive."""

    status_label = serializers.CharField(source="get_status_display")
    store_slug = serializers.CharField(source="store.slug", default=None)

    class Meta:
        model = SellerApplication
        fields = [
            "id", "status", "status_label", "store_name", "review_note", "store_slug",
            "created_at", "reviewed_at",
        ]
