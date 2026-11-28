"""Tests for applying to sell and reviewing applications.
Run them with:   python manage.py test
"""

import os

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.core import mail
from django.utils import timezone
from rest_framework.authtoken.models import Token

from accounts.models import PhoneVerification

from store.models import Store
from store.tests import fake_jpeg

from . import services
from .models import SellerApplication
from .terms import TERMS_VERSION

User = get_user_model()


def verified_phone(user, phone="08031234567"):
    """As if the user had typed the code we texted them."""
    PhoneVerification.objects.create(user=user, phone=phone, code_hash="x", verified_at=timezone.now())


def photo(name="photo.jpg", data=None):
    return SimpleUploadedFile(name, data if data is not None else fake_jpeg(gps=True), "image/jpeg")


def application_data(**overrides):
    data = {
        "store_name": "Ada's Cakes",
        "description": "Birthday and wedding cakes, baked fresh to order in Yaba.",
        "business_type": "individual",
        "cac_number": "",
        "area": "Yaba",
        "latitude": "6.51234",
        "longitude": "3.37891",
        "location_accuracy_m": "25",
        "street_address": "12 Herbert Macaulay Way, near the bus stop",
        "legal_name": "Adaeze Okafor",
        "phone": "0803 123 4567",
        "id_type": "nin",
        "id_number": "12345678901",
        "selfie_challenge": "Hold up 3 fingers",
        "terms_version": TERMS_VERSION,
        "signature": "adaeze okafor",
        "agree_terms": "true",
        "is_adult": "true",
        "id_photo": photo(),
        "selfie": photo(),
    }
    data.update(overrides)
    return {k: v for k, v in data.items() if v is not None}


class ApplyTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create(username="ada@example.com", email="ada@example.com", first_name="Ada")
        self.auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.user).key}"}
        verified_phone(self.user)

    def apply(self, **overrides):
        return self.client.post("/api/seller-application/", application_data(**overrides), **self.auth)

    def test_apply_creates_a_pending_application_not_a_store(self):
        res = self.apply()
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual(res.json()["status"], "pending")
        self.assertEqual(Store.objects.count(), 0)  # not until approved
        app = SellerApplication.objects.get()
        self.assertEqual((app.phone, app.area, app.signature), ("08031234567", "Yaba, Lagos", "adaeze okafor"))
        self.assertEqual(app.terms_version, TERMS_VERSION)
        self.assertIsNotNone(app.agreed_at)
        # The user now shows as "in review".
        me = self.client.get("/api/auth/me/", **self.auth).json()
        self.assertEqual(me["seller_application"], "pending")
        self.assertEqual(self.client.get("/api/seller-application/", **self.auth).json()["status"], "pending")

    def test_documents_are_private_and_cleaned(self):
        self.apply()
        app = SellerApplication.objects.get()
        for f in (app.id_photo, app.selfie):
            path = f.path
            self.assertTrue(path.startswith(str(settings.PRIVATE_UPLOADS_ROOT)))
            self.assertFalse(path.startswith(str(settings.MEDIA_ROOT)))
            with open(path, "rb") as fh:
                self.assertNotIn(b"GPS", fh.read())  # hidden data removed
            with self.assertRaises(ValueError):
                f.url  # no public address
        # The status API never sends documents or ID numbers back.
        body = self.client.get("/api/seller-application/", **self.auth).content
        self.assertNotIn(b"12345678901", body)
        self.assertNotIn(b"id_photo", body)

    def test_without_gps_uses_the_area_centre(self):
        self.apply(latitude=None, longitude=None, location_accuracy_m=None)
        app = SellerApplication.objects.get()
        self.assertEqual((app.latitude, app.longitude, app.location_accuracy_m), (6.5095, 3.3711, None))

    def test_checks(self):
        cases = {
            "agree_terms": {"agree_terms": "false"},
            "is_adult": {"is_adult": "false"},
            "signature": {"signature": "Someone Else"},
            "id_number": {"id_number": "123"},
            "phone": {"phone": "12345"},
            "legal_name": {"legal_name": "Ada", "signature": "Ada"},
            "terms_version": {"terms_version": "old"},
            "cac_number": {"business_type": "registered", "cac_number": "nope"},
            "latitude": {"latitude": "51.5", "longitude": "-0.12"},  # London
            "selfie": {"selfie": photo(data=b"<html>not a photo</html>")},
            "description": {"description": "cakes"},
            "area": {"area": "Atlantis"},
        }
        for field, overrides in cases.items():
            with self.subTest(field=field):
                cache.clear()
                res = self.apply(**overrides)
                self.assertEqual(res.status_code, 400, res.content)
                self.assertIn(field, res.json())
        self.assertEqual(SellerApplication.objects.count(), 0)

    def test_phone_must_be_verified_by_this_account(self):
        res = self.apply(phone="0812 345 6789")  # a different, unverified number
        self.assertEqual(res.status_code, 400)
        self.assertIn("Verify this phone number", res.json()["phone"][0])
        # Someone else having verified it doesn't count.
        other = User.objects.create(username="other@example.com")
        verified_phone(other, "08123456789")
        cache.clear()
        self.assertEqual(self.apply(phone="08123456789").status_code, 400)

    def test_missing_selfie_is_refused(self):
        data = application_data()
        del data["selfie"]
        res = self.client.post("/api/seller-application/", data, **self.auth)
        self.assertIn("selfie", res.json())

    def test_only_one_application_in_review_at_a_time(self):
        self.apply()
        res = self.apply()
        self.assertEqual(res.status_code, 400)
        self.assertIn("already being reviewed", res.json()["detail"])

    def test_sellers_cant_apply_again(self):
        Store.objects.create(owner=self.user, name="Mine", slug="mine")
        self.assertEqual(self.apply().status_code, 400)

    def test_needs_login(self):
        self.assertEqual(self.client.post("/api/seller-application/", {}).status_code, 401)

    def test_terms_are_public(self):
        terms = self.client.get("/api/seller-terms/").json()
        self.assertEqual(terms["version"], TERMS_VERSION)
        self.assertGreater(len(terms["sections"]), 5)


class ReviewTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create(username="ada@example.com", email="ada@example.com")
        self.auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.user).key}"}
        verified_phone(self.user)
        self.client.post("/api/seller-application/", application_data(), **self.auth)
        self.app = SellerApplication.objects.get()
        self.staff = User.objects.create_superuser("reviewer", "reviewer@example.com", "x-strong-pass-1")

    def test_approval_opens_the_store_with_a_rounded_public_location(self):
        services.approve(self.app, self.staff)
        store = Store.objects.get(owner=self.user)
        self.assertEqual((store.name, store.slug, store.location), ("Ada's Cakes", "adas-cakes", "Yaba, Lagos"))
        # Buyers see ~1 km precision, not the seller's exact GPS spot.
        self.assertEqual((store.latitude, store.longitude), (6.51, 3.38))
        me = self.client.get("/api/auth/me/", **self.auth).json()
        self.assertEqual(me["store"]["slug"], "adas-cakes")
        self.assertEqual(me["seller_application"], "approved")
        # Approving twice doesn't make a second store.
        services.approve(self.app, self.staff)
        self.assertEqual(Store.objects.count(), 1)

    def test_rejection_needs_a_reason_and_allows_reapplying(self):
        with self.assertRaises(ValueError):
            services.reject(self.app, self.staff, "  ")
        services.reject(self.app, self.staff, "The selfie doesn't match the ID photo.")
        status = self.client.get("/api/seller-application/", **self.auth).json()
        self.assertEqual(status["status"], "rejected")
        self.assertEqual(status["review_note"], "The selfie doesn't match the ID photo.")
        self.assertEqual(Store.objects.count(), 0)
        cache.clear()
        res = self.client.post("/api/seller-application/", application_data(), **self.auth)
        self.assertEqual(res.status_code, 201)

    def test_approval_emails_the_applicant(self):
        with self.captureOnCommitCallbacks(execute=True):
            services.approve(self.app, self.staff)
        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.to, ["ada@example.com"])
        self.assertEqual(email.subject, "Your store is approved")
        self.assertIn("Hello Adaeze", email.body)
        self.assertIn("/dashboard/products/new", email.body)
        self.assertIn("/stores/adas-cakes", email.body)

    def test_rejection_emails_the_reason(self):
        with self.captureOnCommitCallbacks(execute=True):
            services.reject(self.app, self.staff, "Your ID photo is blurry.")
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Your ID photo is blurry.", mail.outbox[0].body)
        self.assertIn("/sell", mail.outbox[0].body)

    def test_email_failure_doesnt_undo_approval(self):
        from unittest import mock
        with mock.patch("sellers.emails.send_mail", side_effect=OSError("SMTP down")), \
                self.assertLogs("sellers.emails", level="ERROR") as logs:
            with self.captureOnCommitCallbacks(execute=True):
                services.approve(self.app, self.staff)
        self.assertIn("Couldn't email ada@example.com", logs.output[0])
        self.app.refresh_from_db()
        self.assertEqual(self.app.status, SellerApplication.APPROVED)
        self.assertTrue(Store.objects.filter(owner=self.user).exists())

    def test_admin_approve_through_the_review_form(self):
        self.client.force_login(self.staff)
        url = f"/admin/sellers/sellerapplication/{self.app.pk}/change/"
        self.assertEqual(self.client.get(url).status_code, 200)
        res = self.client.post(url, {"decision": "approve", "review_note": ""})
        self.assertEqual(res.status_code, 302)
        self.assertTrue(Store.objects.filter(owner=self.user).exists())

    def test_admin_reject_without_reason_is_refused(self):
        self.client.force_login(self.staff)
        url = f"/admin/sellers/sellerapplication/{self.app.pk}/change/"
        res = self.client.post(url, {"decision": "reject", "review_note": ""})
        self.assertEqual(res.status_code, 200)  # form shown again with an error
        self.app.refresh_from_db()
        self.assertEqual(self.app.status, SellerApplication.PENDING)

    def test_documents_open_for_staff_only(self):
        url = f"/admin/sellers/sellerapplication/{self.app.pk}/document/selfie/"
        # Not logged in to the admin: sent to the login page, no photo.
        res = self.client.get(url)
        self.assertEqual(res.status_code, 302)
        # A normal logged-in user (not staff): same.
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(url).status_code, 302)
        # Staff: the photo.
        self.client.force_login(self.staff)
        res = self.client.get(url)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res["Content-Type"], "image/jpeg")
        self.assertIn("no-store", res["Cache-Control"])
        res.close()  # release the file (Windows can't delete open files)
        self.assertEqual(self.client.get(url.replace("selfie", "secret")).status_code, 404)

    def tearDown(self):
        for f in (self.app.id_photo, self.app.selfie):
            if f and os.path.exists(f.path):
                os.remove(f.path)
