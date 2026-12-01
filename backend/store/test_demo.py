"""The "Try the seller side" sandbox (store/demo.py)."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from orders.services import CheckoutProblem, start_checkout

from .models import Product, Store
from .tests import make_product, make_store

DELIVERY = {
    "delivery_name": "Ada", "delivery_phone": "08031234567",
    "delivery_area": "Yaba", "delivery_address": "1 Herbert Macaulay Way",
}


class DemoSellerTests(TestCase):
    def setUp(self):
        cache.clear()  # the "10 sandboxes an hour" limit is counted in the cache

    def start_demo(self):
        """Tap "Try the seller side": returns the sandbox token and user."""
        res = self.client.post("/api/auth/demo-seller/")
        self.assertEqual(res.status_code, 201)
        return res.json()["token"], res.json()["user"]

    def as_(self, token):
        return {"HTTP_AUTHORIZATION": f"Token {token}"}

    def add_product(self, token, name="Sandbox cake", stock=3):
        res = self.client.post(
            "/api/my-store/products/", {"name": name, "price": 2500, "stock": stock},
            content_type="application/json", **self.as_(token),
        )
        self.assertEqual(res.status_code, 201, res.content)
        return res.json()["id"]

    def product_names(self, path, token=None):
        headers = self.as_(token) if token else {}
        return [p["name"] for p in self.client.get(path, **headers).json()]

    def test_starts_a_logged_in_seller_with_an_empty_demo_store(self):
        token, user = self.start_demo()
        self.assertTrue(user["store"]["is_demo"])
        me = self.client.get("/api/auth/me/", **self.as_(token)).json()
        self.assertEqual(me["store"]["slug"], user["store"]["slug"])
        self.assertEqual(self.client.get("/api/my-store/products/", **self.as_(token)).json(), [])

    def test_each_visitor_gets_their_own_sandbox(self):
        _, first = self.start_demo()
        _, second = self.start_demo()
        self.assertNotEqual(first["store"]["slug"], second["store"]["slug"])

    def test_owner_sees_their_product_on_the_shop_and_can_mark_it_sold_out(self):
        token, user = self.start_demo()
        product_id = self.add_product(token)

        self.assertIn("Sandbox cake", self.product_names("/api/products/", token))
        self.assertTrue(self.client.get(f"/api/products/{product_id}/", **self.as_(token)).json()["store_is_demo"])

        res = self.client.patch(
            f"/api/my-store/products/{product_id}/", {"stock": 0},
            content_type="application/json", **self.as_(token),
        )
        self.assertEqual(res.status_code, 200)
        self.assertNotIn("Sandbox cake", self.product_names("/api/products/?in_stock=1", token))

    def test_nobody_else_sees_a_sandbox_store_or_its_products(self):
        token, user = self.start_demo()
        product_id = self.add_product(token)
        slug = user["store"]["slug"]
        other_token, _ = self.start_demo()

        for viewer in (None, other_token):  # a logged-out visitor, and another sandbox
            headers = self.as_(viewer) if viewer else {}
            self.assertNotIn("Sandbox cake", self.product_names("/api/products/", viewer))
            self.assertEqual(self.client.get(f"/api/products/{product_id}/", **headers).status_code, 404)
            self.assertEqual(self.client.get(f"/api/stores/{slug}/", **headers).status_code, 404)
            self.assertEqual(self.client.get(f"/api/stores/{slug}/products/", **headers).json(), [])
            stores = [s["slug"] for s in self.client.get("/api/stores/", **headers).json()]
            self.assertNotIn(slug, stores)

    def test_real_stores_still_show_to_everyone(self):
        make_product(make_store("ada-cakes"), "Chocolate cake")
        token, _ = self.start_demo()
        self.assertIn("Chocolate cake", self.product_names("/api/products/"))
        self.assertIn("Chocolate cake", self.product_names("/api/products/", token))

    def test_nobody_can_buy_from_a_sandbox_store(self):
        token, _ = self.start_demo()
        product_id = self.add_product(token)
        buyer = get_user_model().objects.create(username="buyer", email="buyer@example.com")
        with self.assertRaises(CheckoutProblem):
            start_checkout(buyer, [{"product": product_id, "quantity": 1}], DELIVERY)

    def test_payouts_are_switched_off(self):
        token, _ = self.start_demo()
        res = self.client.put(
            "/api/my-store/payout-account/", {"bank_code": "044", "account_number": "0123456789"},
            content_type="application/json", **self.as_(token),
        )
        self.assertEqual(res.status_code, 403)

    def test_sandboxes_older_than_a_day_are_cleared_when_a_new_one_starts(self):
        _, old = self.start_demo()
        get_user_model().objects.filter(id=old["id"]).update(
            date_joined=timezone.now() - timedelta(hours=25)
        )
        _, new = self.start_demo()
        self.assertFalse(Store.objects.filter(slug=old["store"]["slug"]).exists())
        self.assertTrue(Store.objects.filter(slug=new["store"]["slug"]).exists())
        self.assertFalse(Product.objects.filter(store__slug=old["store"]["slug"]).exists())
