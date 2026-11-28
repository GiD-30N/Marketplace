"""Sign up, log in, and "who am I" as JSON.

We use Django's built-in User. People log in with their email, so the
email is also saved as the username (lowercased, so "Ada@x.com" and
"ada@x.com" are the same person). Their name goes in first_name.

There's no separate "buyer" or "seller" account: everyone can buy, and a
user becomes a seller by opening a store (see MyStore in store/views.py).
"""

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """What the frontend knows about the logged-in user."""

    name = serializers.CharField(source="first_name")
    # {"name": "Ada's Cakes", "slug": "ada-cakes"} if they sell, else null
    store = serializers.SerializerMethodField()
    # Their latest application to sell: "pending" | "approved" | "rejected" | null
    seller_application = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "name", "email", "store", "seller_application"]

    def get_store(self, user):
        store = getattr(user, "store", None)  # None if they have no store
        return {"name": store.name, "slug": store.slug} if store else None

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
