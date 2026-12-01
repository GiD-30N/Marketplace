"""Sign up, log in, and "who am I" as JSON.

We use Django's built-in User. People log in with their email, so the
email is also saved as the username (lowercased, so "Ada@x.com" and
"ada@x.com" are the same person). Their name goes in first_name.

There's no separate "buyer" or "seller" account: everyone can buy, and a
user becomes a seller by opening a store (see MyStore in store/views.py).
"""

import re

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from orders.serializers import NG_PHONE
from store.areas import AREAS

from .models import SupportCase, profile_for

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """What the frontend knows about the logged-in user."""

    name = serializers.CharField(source="first_name")
    # {"name": "Ada's Cakes", "slug": "ada-cakes", "is_demo": false} if they sell, else null
    store = serializers.SerializerMethodField()
    # Their latest application to sell: "pending" | "approved" | "rejected" | null
    seller_application = serializers.SerializerMethodField()
    # Google profile picture, or "" (the site shows a placeholder)
    avatar_url = serializers.SerializerMethodField()
    # False for Google-only accounts: Settings offers "Set a password" instead
    has_password = serializers.SerializerMethodField()
    # Saved delivery details: {"name", "phone", "area", "address"} ("" if unset)
    delivery = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "name", "email", "store", "seller_application",
            "avatar_url", "has_password", "delivery",
        ]

    def get_avatar_url(self, user):
        return profile_for(user).avatar_url

    def get_has_password(self, user):
        return user.has_usable_password()

    def get_delivery(self, user):
        p = profile_for(user)
        return {
            "name": p.delivery_name,
            "phone": p.delivery_phone,
            "area": p.delivery_area,
            "address": p.delivery_address,
        }

    def get_store(self, user):
        store = getattr(user, "store", None)  # None if they have no store
        if store is None:
            return None
        return {"name": store.name, "slug": store.slug, "is_demo": store.is_demo}

    def get_seller_application(self, user):
        latest = user.seller_applications.order_by("-created_at").first()
        return latest.status if latest else None


class SignupSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate_email(self, email):
        email = email.strip().lower()
        if User.objects.filter(username=email).exists():
            raise serializers.ValidationError("An account with this email already exists. Log in instead.")
        return email

    def validate(self, data):
        # Django's password rules: at least 8 characters, not too common,
        # not all numbers, not too like the name or email.
        user = User(username=data["email"], email=data["email"], first_name=data["name"])
        try:
            validate_password(data["password"], user)
        except DjangoValidationError as error:  # turn Django's error into DRF's
            raise serializers.ValidationError({"password": list(error.messages)})
        return data

    def create(self, data):
        return User.objects.create_user(
            username=data["email"],
            email=data["email"],
            password=data["password"],
            first_name=data["name"].strip(),
        )


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate(self, data):
        user = authenticate(username=data["email"].strip().lower(), password=data["password"])
        if user is None:
            # Same message either way, so nobody can test which emails have accounts.
            raise serializers.ValidationError("Wrong email or password.")
        data["user"] = user
        return data


# ---- Settings ----

class ProfileUpdateSerializer(serializers.Serializer):
    """PATCH /api/auth/me/: change the name and/or the saved delivery details.
    Send only what changes. Empty delivery fields clear them."""

    name = serializers.CharField(max_length=150, required=False)
    delivery_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    delivery_phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    delivery_area = serializers.CharField(max_length=100, required=False, allow_blank=True)
    delivery_address = serializers.CharField(max_length=300, required=False, allow_blank=True)

    def validate_name(self, name):
        name = name.strip()
        if not name:
            raise serializers.ValidationError("Enter your name.")
        return name

    # The same rules as checkout (orders/serializers.py), so a saved address
    # always passes there.
    def validate_delivery_phone(self, phone):
        if not phone.strip():
            return ""
        match = NG_PHONE.match(re.sub(r"[\s\-()]", "", phone))
        if not match:
            raise serializers.ValidationError("Enter a Nigerian phone number, like 0803 123 4567.")
        return "0" + match.group(1)

    def validate_delivery_area(self, name):
        if not name.strip():
            return ""
        for area in AREAS:
            if area["name"].lower() == name.strip().lower():
                return area["name"]
        raise serializers.ValidationError("Pick your area from the list.")

    def validate_delivery_address(self, address):
        address = address.strip()
        if address and len(address) < 8:
            raise serializers.ValidationError("Add your full address, so sellers can find you.")
        return address

    def save(self, user):
        data = self.validated_data
        if "name" in data:
            user.first_name = data["name"]
            user.save(update_fields=["first_name"])
        profile = profile_for(user)
        changed = [f for f in ("delivery_name", "delivery_phone", "delivery_area", "delivery_address") if f in data]
        for field in changed:
            setattr(profile, field, data[field].strip())
        if changed:
            profile.save(update_fields=changed)
        return user


class PasswordSerializer(serializers.Serializer):
    """POST /api/auth/password/: change it, or set one for a Google-only account.
    Changing needs the current password; setting the first one doesn't."""

    current_password = serializers.CharField(required=False, allow_blank=True, write_only=True)
    new_password = serializers.CharField(write_only=True)

    def validate(self, data):
        user = self.context["user"]
        if user.has_usable_password() and not user.check_password(data.get("current_password") or ""):
            raise serializers.ValidationError({"current_password": ["That's not your current password."]})
        try:
            validate_password(data["new_password"], user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({"new_password": list(error.messages)})
        return data


class SupportCaseSerializer(serializers.ModelSerializer):
    topic_label = serializers.CharField(source="get_topic_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = SupportCase
        fields = [
            "id", "topic", "topic_label", "order", "message",
            "status", "status_label", "reply", "created_at", "updated_at",
        ]
        read_only_fields = ["status", "reply", "created_at", "updated_at"]

    def validate_order(self, order):
        # Only one of their own orders (an unknown id looks the same as someone else's)
        if order is not None and order.checkout.buyer_id != self.context["user"].id:
            raise serializers.ValidationError("Pick one of your orders.")
        return order

    def validate_message(self, message):
        message = message.strip()
        if len(message) < 10:
            raise serializers.ValidationError("Tell us a little more, so we can help.")
        return message
