"""Account endpoints.

How login works (token login):
  1. Sign up or log in -> the backend replies with a token, a long random
     string that stands for "this user".
  2. The frontend saves the token in the browser and sends it with every
     request, in a header:  Authorization: Token <token>
  3. Django reads that header and knows who is asking (request.user).
  4. Log out -> the token is deleted, so it stops working everywhere.

Sign up and log in are rate limited (see REST_FRAMEWORK in settings.py),
so nobody can guess passwords thousands of times a minute.
"""

from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .google import GoogleUnavailable, verify_google_credential
from .models import PhoneVerification, SupportCase, profile_for
from .phone import PhoneError, check_code, send_code
from .sms import SmsError
from .serializers import (
    LoginSerializer, PasswordSerializer, ProfileUpdateSerializer, SignupSerializer,
    SupportCaseSerializer, UserSerializer,
)

User = get_user_model()


def token_reply(user, http_status=status.HTTP_200_OK):
    token, _ = Token.objects.get_or_create(user=user)
    return Response({"token": token.key, "user": UserSerializer(user).data}, status=http_status)


class Signup(APIView):
    """POST /api/auth/signup/  {"name", "email", "password"}  -> {"token", "user"}"""

    throttle_scope = "auth"

    def post(self, request):
        serializer = SignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return token_reply(serializer.save(), status.HTTP_201_CREATED)


class Login(APIView):
    """POST /api/auth/login/  {"email", "password"}  -> {"token", "user"}"""

    throttle_scope = "auth"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return token_reply(serializer.validated_data["user"])


class GoogleLogin(APIView):
    """POST /api/auth/google/  {"credential": "<Google ID token>"}  -> {"token", "user"}

    How "Continue with Google" works:
      1. Google's button (on the frontend) asks the person to pick their
         Google account, then hands us a "credential": a token signed by
         Google that says "this is ada@gmail.com".
      2. We ask Google if it's genuine, made for our Client ID, and not
         expired (see google.py). Only Google can make a valid one.
      3. We log them in to the account with that email, or create one.
         Works for both log in and sign up.

    Someone who signed up with a password can also use Google with the same
    email: Google has confirmed they own that email, so it's the same person.
    """

    throttle_scope = "auth"

    def post(self, request):
        if not settings.GOOGLE_CLIENT_ID:
            return Response(
                {"detail": "Google sign-in isn't set up on this server."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        credential = request.data.get("credential")
        if not isinstance(credential, str) or not credential:
            return Response({"detail": "Missing Google credential."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            info = verify_google_credential(credential, settings.GOOGLE_CLIENT_ID)
        except GoogleUnavailable:
            return Response(
                {"detail": "Couldn't reach Google. Check your connection and try again."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except ValueError:  # fake, wrong Client ID, or expired
            return Response(
                {"detail": "Google sign-in failed. Please try again."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        email = (info.get("email") or "").strip().lower()
        if not email or not info.get("email_verified"):
            return Response(
                {"detail": "Your Google account's email isn't verified."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = User.objects.filter(username=email).first()
        created = user is None
        if created:
            user = User(
                username=email,
                email=email,
                first_name=(info.get("given_name") or info.get("name") or email.split("@")[0])[:150],
            )
            user.set_unusable_password()  # they log in with Google, not a password
            user.save()
        # Keep their Google profile picture up to date (shown as their avatar).
        picture = info.get("picture") or ""
        if picture.startswith("https://") and len(picture) <= 500:
            profile = profile_for(user)
            if profile.avatar_url != picture:
                profile.avatar_url = picture
                profile.save(update_fields=["avatar_url"])
        return token_reply(user, status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class DemoSeller(APIView):
    """POST /api/auth/demo-seller/  -> {"token", "user"} for a fresh sandbox
    seller account with an empty store (see store/demo.py). No sign-up needed."""

    throttle_scope = "demo"

    def post(self, request):
        from store.demo import create_demo_seller

        return token_reply(create_demo_seller(), status.HTTP_201_CREATED)


class Logout(APIView):
    """POST /api/auth/logout/  -> deletes the token, so it can't be used again."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        request.auth.delete()  # request.auth is the Token that was sent
        return Response(status=status.HTTP_204_NO_CONTENT)


class Me(APIView):
    """GET /api/auth/me/  -> the logged-in user (401 if the token is missing or old).
    PATCH {"name", "delivery_name", "delivery_phone", "delivery_area",
           "delivery_address"} (any of them) -> the updated user."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def patch(self, request):
        serializer = ProfileUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(request.user)
        return Response(UserSerializer(request.user).data)


class ChangePassword(APIView):
    """POST /api/auth/password/  {"current_password", "new_password"}
    Google-only accounts leave out current_password (they're setting their
    first one). Stays logged in on this device."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "auth"

    def post(self, request):
        serializer = PasswordSerializer(data=request.data, context={"user": request.user})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        return Response(UserSerializer(request.user).data)


class SupportCases(APIView):
    """GET  /api/support/cases/  -> the user's cases, newest first, with replies.
    POST /api/support/cases/  {"topic", "message", "order" (optional id)}
    The team answers in the admin panel."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "support"

    def get_throttles(self):
        # Limit sending new cases, not reading them.
        return super().get_throttles() if self.request.method == "POST" else []

    def get(self, request):
        cases = SupportCase.objects.filter(user=request.user)[:50]
        return Response(SupportCaseSerializer(cases, many=True).data)

    def post(self, request):
        serializer = SupportCaseSerializer(data=request.data, context={"user": request.user})
        serializer.is_valid(raise_exception=True)
        case = serializer.save(user=request.user)
        return Response(SupportCaseSerializer(case).data, status=status.HTTP_201_CREATED)


# ---- Phone verification ----

def tidy_phone(raw):
    """"0803 123 4567" / "+2348031234567" -> "08031234567", or None if not a Nigerian mobile."""
    import re

    from orders.serializers import NG_PHONE

    match = NG_PHONE.match(re.sub(r"[\s\-()]", "", str(raw or "")))
    return "0" + match.group(1) if match else None


class SendPhoneCode(APIView):
    """POST /api/auth/phone/send/  {"phone"} -> texts a 6-digit code.

    In development (SMS_BACKEND = "console" and DEBUG on) the reply also
    includes the code as "dev_code", so you can test without real SMS.
    """

    permission_classes = [IsAuthenticated]
    throttle_scope = "phone"

    def post(self, request):
        phone = tidy_phone(request.data.get("phone"))
        if phone is None:
            return Response(
                {"phone": ["Enter a Nigerian mobile number, like 0803 123 4567."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            code = send_code(request.user, phone)
        except PhoneError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        except SmsError:
            return Response(
                {"detail": "We couldn't send the text just now. Please try again in a few minutes."},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        reply = {"phone": phone, "expires_in": PhoneVerification.CODE_LIFETIME_SECONDS}
        if settings.DEBUG and settings.SMS_BACKEND == "console":
            reply["dev_code"] = code  # development only: there's no real SMS
        return Response(reply)


class CheckPhoneCode(APIView):
    """POST /api/auth/phone/verify/  {"phone", "code"} -> {"phone", "verified": true}"""

    permission_classes = [IsAuthenticated]
    throttle_scope = "phone"

    def post(self, request):
        phone = tidy_phone(request.data.get("phone"))
        if phone is None:
            return Response({"phone": ["Enter a Nigerian mobile number."]}, status=status.HTTP_400_BAD_REQUEST)
        try:
            check_code(request.user, phone, str(request.data.get("code", "")))
        except PhoneError as error:
            return Response({"code": [str(error)]}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"phone": phone, "verified": True})
