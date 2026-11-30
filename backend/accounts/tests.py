"""Tests for sign up, log in (password and Google), log out, and opening a store.
Run them with:   python manage.py test
"""

import re
import time
from datetime import timedelta
from unittest import mock

import requests

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.models import PhoneVerification
from accounts.phone import is_verified
from store.models import Store

User = get_user_model()
GOOD_PASSWORD = "plantain-jollof-42"


class AccountTestCase(TestCase):
    def setUp(self):
        cache.clear()  # the rate limit counts attempts in the cache; start each test fresh

    def post(self, path, data, token=None):
        headers = {"HTTP_AUTHORIZATION": f"Token {token}"} if token else {}
        return self.client.post(path, data, content_type="application/json", **headers)

    def get(self, path, token=None):
        headers = {"HTTP_AUTHORIZATION": f"Token {token}"} if token else {}
        return self.client.get(path, **headers)

    def signup(self, email="Ada@Example.com", password=GOOD_PASSWORD, name="Ada"):
        return self.post("/api/auth/signup/", {"name": name, "email": email, "password": password})


class SignupLoginTests(AccountTestCase):
    def test_signup_returns_a_token_that_works(self):
        res = self.signup()
        self.assertEqual(res.status_code, 201)
        me = self.get("/api/auth/me/", res.json()["token"]).json()
        self.assertEqual(me, {"id": me["id"], "name": "Ada", "email": "ada@example.com",
                              "store": None, "seller_application": None,
                              "avatar_url": "", "has_password": True,
                              "delivery": {"name": "", "phone": "", "area": "", "address": ""}})

    def test_email_is_case_insensitive(self):
        self.signup(email="Ada@Example.com")
        self.assertEqual(self.signup(email="ada@example.com").status_code, 400)
        res = self.post("/api/auth/login/", {"email": "ADA@example.com", "password": GOOD_PASSWORD})
        self.assertEqual(res.status_code, 200)

    def test_weak_password_is_refused(self):
        res = self.signup(password="12345678")
        self.assertEqual(res.status_code, 400)
        self.assertIn("password", res.json())

    def test_wrong_password_is_refused(self):
        self.signup()
        res = self.post("/api/auth/login/", {"email": "ada@example.com", "password": "nope-nope-nope"})
        self.assertEqual(res.status_code, 400)
        self.assertNotIn("token", res.json())

    def test_logout_kills_the_token(self):
        token = self.signup().json()["token"]
        self.assertEqual(self.post("/api/auth/logout/", {}, token).status_code, 204)
        self.assertEqual(self.get("/api/auth/me/", token).status_code, 401)

    def test_me_needs_login(self):
        self.assertEqual(self.get("/api/auth/me/").status_code, 401)

    def test_login_attempts_are_rate_limited(self):
        self.signup()
        codes = [
            self.post("/api/auth/login/", {"email": "ada@example.com", "password": "guess-guess"}).status_code
            for _ in range(12)
        ]
        self.assertEqual(codes[-1], 429)  # "Too many requests"

    def test_browsing_still_works_without_login(self):
        self.assertEqual(self.get("/api/products/").status_code, 200)


class MyStoreTests(AccountTestCase):
    """Stores are no longer opened instantly; see sellers/tests.py for applying."""

    def setUp(self):
        super().setUp()
        self.token = self.signup().json()["token"]

    def test_cant_open_a_store_directly_any_more(self):
        res = self.post("/api/my-store/", {"name": "Ada's Cakes", "area": "Yaba"}, self.token)
        self.assertEqual(res.status_code, 405)  # "method not allowed"
        self.assertEqual(Store.objects.count(), 0)

    def test_no_store_yet_is_404(self):
        self.assertEqual(self.get("/api/my-store/", self.token).status_code, 404)

    def test_needs_login(self):
        self.assertEqual(self.client.get("/api/my-store/").status_code, 401)


CLIENT_ID = "test-client-id.apps.googleusercontent.com"


def google_reply(status_code=200, **overrides):
    """A fake reply from Google's tokeninfo service."""
    body = {
        "aud": CLIENT_ID,
        "iss": "https://accounts.google.com",
        "exp": str(int(time.time()) + 3600),
        "email": "chioma@gmail.com",
        "email_verified": "true",  # Google sends these as strings
        "given_name": "Chioma",
        **overrides,
    }
    reply = mock.Mock(status_code=status_code)
    reply.json.return_value = body
    return reply


@override_settings(GOOGLE_CLIENT_ID=CLIENT_ID)
class GoogleLoginTests(AccountTestCase):
    """Google is replaced with a fake (mock.patch), so these tests don't
    need the internet or a real Google account."""

    def google(self, reply=None, error=None):
        fake = {"side_effect": error} if error else {"return_value": reply or google_reply()}
        with mock.patch("accounts.google.requests.get", **fake):
            return self.post("/api/auth/google/", {"credential": "fake-google-token"})

    def test_new_google_user_gets_an_account(self):
        res = self.google(google_reply(email="Chioma@Gmail.com"))
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["user"]["email"], "chioma@gmail.com")
        self.assertEqual(res.json()["user"]["name"], "Chioma")
        # No password, so nobody can log in to it with one.
        self.assertFalse(User.objects.get(username="chioma@gmail.com").has_usable_password())

    def test_existing_email_logs_into_the_same_account(self):
        first_id = self.signup(email="chioma@gmail.com").json()["user"]["id"]
        res = self.google()
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["user"]["id"], first_id)
        self.assertEqual(User.objects.count(), 1)

    def test_unverified_email_is_refused(self):
        self.assertEqual(self.google(google_reply(email_verified="false")).status_code, 400)
        self.assertEqual(User.objects.count(), 0)

    def test_sign_in_made_for_another_app_is_refused(self):
        res = self.google(google_reply(aud="someone-elses-app.apps.googleusercontent.com"))
        self.assertEqual(res.status_code, 400)
        self.assertEqual(User.objects.count(), 0)

    def test_not_from_google_is_refused(self):
        self.assertEqual(self.google(google_reply(iss="evil.example.com")).status_code, 400)

    def test_expired_is_refused(self):
        self.assertEqual(self.google(google_reply(exp="1000")).status_code, 400)

    def test_google_says_fake(self):
        res = self.google(google_reply(status_code=400))
        self.assertEqual(res.status_code, 400)
        self.assertNotIn("token", res.json())

    def test_google_unreachable(self):
        res = self.google(error=requests.ConnectionError())
        self.assertEqual(res.status_code, 503)

    @override_settings(GOOGLE_CLIENT_ID="")
    def test_not_set_up_says_so(self):
        self.assertEqual(self.post("/api/auth/google/", {"credential": "x"}).status_code, 503)


class PasswordLikeNameOrEmailTests(AccountTestCase):
    """The "not too like your name or email" rule (accounts/validators.py)."""

    EMAIL = "adebayo.oluwaseun@yahoo.com"

    def signup_with(self, password, name="Seun"):
        return self.signup(email=self.EMAIL, name=name, password=password)

    def test_passwords_that_just_share_letters_are_fine(self):
        # Django's old check refused these two.
        for password in ["Seun@Lagos1x", "yoabade#2024"]:
            with self.subTest(password=password):
                cache.clear()
                User.objects.all().delete()
                self.assertEqual(self.signup_with(password).status_code, 201)

    def test_passwords_made_from_the_email_are_refused(self):
        for password in ["Adebayo123!", "Oluwaseun2024", "adebayo.oluwaseun"]:
            with self.subTest(password=password):
                res = self.signup_with(password)
                self.assertEqual(res.status_code, 400)
                self.assertIn("too like your email", " ".join(res.json()["password"]))
                self.assertNotIn("username", " ".join(res.json()["password"]))

    def test_password_made_from_the_name_is_refused(self):
        res = self.signup(email="ada@example.com", name="Chiamaka", password="Chiamaka#2024")
        self.assertEqual(res.status_code, 400)
        self.assertIn("too like your name", " ".join(res.json()["password"]))

    def test_email_domain_is_ignored(self):
        # "gmail" is in everyone's email; a password like it says nothing about the person.
        res = self.signup(email="kemi@gmail.com", name="Kemi", password="Gmail-Lagos-77")
        self.assertEqual(res.status_code, 201)


@override_settings(DEBUG=False)
class PhoneVerificationTests(AccountTestCase):
    def setUp(self):
        super().setUp()
        from accounts import sms
        sms.SENT.clear()
        self.sent = sms.SENT
        self.token = self.signup().json()["token"]

    def send(self, phone="0803 123 4567"):
        return self.post("/api/auth/phone/send/", {"phone": phone}, self.token)

    def verify(self, code, phone="08031234567"):
        return self.post("/api/auth/phone/verify/", {"phone": phone, "code": code}, self.token)

    def texted_code(self):
        return re.search(r"\b(\d{6})\b", self.sent[-1][1]).group(1)

    def test_send_and_verify(self):
        res = self.send()
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("dev_code", res.json())  # never shown outside development
        self.assertEqual(self.sent[-1][0], "08031234567")
        self.assertEqual(self.verify(self.texted_code()).json(), {"phone": "08031234567", "verified": True})
        user = User.objects.get(username="ada@example.com")
        self.assertTrue(is_verified(user, "08031234567"))

    def test_code_is_stored_hashed(self):
        self.send()
        saved = PhoneVerification.objects.get()
        self.assertNotIn(self.texted_code(), saved.code_hash)

    def test_wrong_code_counts_down_then_locks(self):
        self.send()
        right = self.texted_code()
        wrong = "000000" if right != "000000" else "111111"
        for left in (4, 3, 2, 1):
            self.assertIn(f"{left} tr", self.verify(wrong).json()["code"][0])
        self.verify(wrong)
        res = self.verify(right)  # even the right code is refused now
        self.assertIn("new code", res.json()["code"][0])

    def test_code_expires(self):
        self.send()
        PhoneVerification.objects.update(created_at=timezone.now() - timedelta(minutes=11))
        self.assertIn("expired", self.verify(self.texted_code()).json()["code"][0])

    def test_must_wait_before_resending(self):
        self.send()
        res = self.send()
        self.assertEqual(res.status_code, 400)
        self.assertIn("wait", res.json()["detail"])
        self.assertEqual(len(self.sent), 1)

    def test_bad_number_is_refused(self):
        self.assertEqual(self.send("12345").status_code, 400)
        self.assertEqual(self.sent, [])

    def test_needs_login(self):
        self.assertEqual(self.post("/api/auth/phone/send/", {"phone": "08031234567"}).status_code, 401)

    @override_settings(DEBUG=True, SMS_BACKEND="console")
    def test_development_shows_the_code(self):
        with mock.patch("builtins.print"):  # keep the test output clean
            res = self.send()
        self.assertRegex(res.json()["dev_code"], r"^\d{6}$")


# ---- Settings: profile, password, Google picture, support cases ----

class SettingsTests(AccountTestCase):
    def setUp(self):
        super().setUp()
        self.token = self.signup().json()["token"]

    def patch(self, data, token=None):
        return self.client.patch(
            "/api/auth/me/", data, content_type="application/json",
            HTTP_AUTHORIZATION=f"Token {token or self.token}",
        )

    def test_me_has_avatar_password_and_delivery(self):
        me = self.get("/api/auth/me/", self.token).json()
        self.assertEqual(me["avatar_url"], "")
        self.assertTrue(me["has_password"])
        self.assertEqual(me["delivery"], {"name": "", "phone": "", "area": "", "address": ""})

    def test_save_name_and_delivery_address(self):
        res = self.patch({
            "name": "Ada Obi", "delivery_name": "Ada Obi", "delivery_phone": "+234 803 123 4567",
            "delivery_area": "yaba", "delivery_address": "12 Herbert Macaulay Way",
        })
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["name"], "Ada Obi")
        self.assertEqual(res.json()["delivery"], {
            "name": "Ada Obi", "phone": "08031234567", "area": "Yaba",
            "address": "12 Herbert Macaulay Way",
        })

    def test_bad_delivery_details_are_refused(self):
        res = self.patch({"delivery_phone": "12345", "delivery_area": "Atlantis", "delivery_address": "x"})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(set(res.json()), {"delivery_phone", "delivery_area", "delivery_address"})

    def test_delivery_can_be_cleared(self):
        self.patch({"delivery_address": "12 Herbert Macaulay Way"})
        self.assertEqual(self.patch({"delivery_address": ""}).json()["delivery"]["address"], "")

    def test_change_password_needs_the_current_one(self):
        res = self.post("/api/auth/password/", {"current_password": "wrong", "new_password": "egusi-soup-99"}, self.token)
        self.assertEqual(res.status_code, 400)
        res = self.post("/api/auth/password/", {"current_password": GOOD_PASSWORD, "new_password": "egusi-soup-99"}, self.token)
        self.assertEqual(res.status_code, 200)
        login = self.post("/api/auth/login/", {"email": "ada@example.com", "password": "egusi-soup-99"})
        self.assertEqual(login.status_code, 200)
        # Still logged in on this device
        self.assertEqual(self.get("/api/auth/me/", self.token).status_code, 200)

    def test_weak_new_password_is_refused(self):
        res = self.post("/api/auth/password/", {"current_password": GOOD_PASSWORD, "new_password": "12345678"}, self.token)
        self.assertEqual(res.status_code, 400)
        self.assertIn("new_password", res.json())

    def test_needs_login(self):
        self.assertEqual(self.client.patch("/api/auth/me/", {}, content_type="application/json").status_code, 401)
        self.assertEqual(self.post("/api/auth/password/", {"new_password": "egusi-soup-99"}).status_code, 401)
        self.assertEqual(self.get("/api/support/cases/").status_code, 401)


@override_settings(GOOGLE_CLIENT_ID=CLIENT_ID)
class GoogleProfileTests(AccountTestCase):
    def google(self, **overrides):
        with mock.patch("accounts.google.requests.get", return_value=google_reply(**overrides)):
            return self.post("/api/auth/google/", {"credential": "fake-google-token"})

    def test_google_picture_becomes_the_avatar_and_follows_changes(self):
        res = self.google(picture="https://lh3.googleusercontent.com/a/one")
        self.assertEqual(res.json()["user"]["avatar_url"], "https://lh3.googleusercontent.com/a/one")
        res = self.google(picture="https://lh3.googleusercontent.com/a/two")
        self.assertEqual(res.json()["user"]["avatar_url"], "https://lh3.googleusercontent.com/a/two")

    def test_non_https_picture_is_ignored(self):
        self.assertEqual(self.google(picture="http://example.com/x.jpg").json()["user"]["avatar_url"], "")

    def test_google_only_account_can_set_a_first_password(self):
        token = self.google().json()["token"]
        self.assertFalse(self.get("/api/auth/me/", token).json()["has_password"])
        res = self.post("/api/auth/password/", {"new_password": "egusi-soup-99"}, token)
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["has_password"])
        login = self.post("/api/auth/login/", {"email": "chioma@gmail.com", "password": "egusi-soup-99"})
        self.assertEqual(login.status_code, 200)


class SupportCaseTests(AccountTestCase):
    def setUp(self):
        super().setUp()
        self.token = self.signup().json()["token"]
        self.user = User.objects.get(username="ada@example.com")

    def make_order(self, buyer):
        from orders.models import Checkout, Order
        owner = User.objects.create(username=f"seller-{buyer.id}")
        store = Store.objects.create(owner=owner, name="Shop", slug=f"shop-{buyer.id}")
        checkout = Checkout.objects.create(
            buyer=buyer, reference=f"ref-{buyer.id}", total=1000, delivery_name="A",
            delivery_phone="08031234567", delivery_address="12 Some Street", delivery_area="Yaba, Lagos",
        )
        return Order.objects.create(checkout=checkout, store=store, subtotal=1000)

    def test_report_a_case_and_see_it_listed(self):
        order = self.make_order(self.user)
        res = self.post("/api/support/cases/", {
            "topic": "order", "order": order.id, "message": "My parcel arrived damaged.",
        }, self.token)
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["status"], "open")
        cases = self.get("/api/support/cases/", self.token).json()
        self.assertEqual([c["id"] for c in cases], [res.json()["id"]])
        self.assertEqual(cases[0]["topic_label"], "An order")

    def test_cannot_report_someone_elses_order(self):
        other = User.objects.create(username="other@example.com")
        res = self.post("/api/support/cases/", {
            "topic": "order", "order": self.make_order(other).id, "message": "Where is this order?",
        }, self.token)
        self.assertEqual(res.status_code, 400)
        self.assertIn("order", res.json())

    def test_message_and_topic_are_checked(self):
        res = self.post("/api/support/cases/", {"topic": "nonsense", "message": "hi"}, self.token)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(set(res.json()), {"topic", "message"})

    def test_reply_and_status_cannot_be_set_by_the_user(self):
        res = self.post("/api/support/cases/", {
            "topic": "other", "message": "A question about delivery times.",
            "status": "closed", "reply": "Solved!",
        }, self.token)
        self.assertEqual(res.json()["status"], "open")
        self.assertEqual(res.json()["reply"], "")

    def test_users_only_see_their_own_cases(self):
        self.post("/api/support/cases/", {"topic": "other", "message": "A question about delivery."}, self.token)
        other_token = self.signup(email="bola@example.com", name="Bola").json()["token"]
        self.assertEqual(self.get("/api/support/cases/", other_token).json(), [])
