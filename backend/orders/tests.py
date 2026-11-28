"""Tests for checkout, Paystack payments, and orders.
Run them with:   python manage.py test

Paystack is replaced with fakes (mock.patch), so no internet or real
money is involved.
"""

import hashlib
import hmac
import json
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.authtoken.models import Token

from store.models import Product, Rating, Store

from .models import Checkout, Order

User = get_user_model()
SECRET = "sk_test_fake_secret"
DELIVERY = {
    "delivery_name": "Kemi Ade",
    "delivery_phone": "0803 123 4567",
    "delivery_address": "12 Herbert Macaulay Way",
    "delivery_area": "Yaba",
    "delivery_note": "Call when you're outside",
}


def paystack_says(checkout, status="success", amount=None):
    """What Paystack's verify/webhook reports for a payment."""
    return {
        "status": status,
        "reference": checkout.reference,
        "amount": checkout.total * 100 if amount is None else amount,
        "currency": "NGN",
    }


@override_settings(PAYSTACK_SECRET_KEY=SECRET, FRONTEND_URL="http://localhost:5173")
class OrderTestCase(TestCase):
    def setUp(self):
        cache.clear()  # rate limits
        self.buyer = User.objects.create(username="kemi@example.com", email="kemi@example.com")
        self.ada = self.make_seller("ada")
        self.tobi = self.make_seller("tobi")
        self.cake = Product.objects.create(store=self.ada, name="Cake", price=15000, stock=3)
        self.pie = Product.objects.create(store=self.ada, name="Meat Pie", price=4000, stock=10,
                                          pack_size=4, pack_unit="meat pies")
        self.yam = Product.objects.create(store=self.tobi, name="Yam", price=2000, stock=5)

    def make_seller(self, name):
        owner = User.objects.create(username=f"{name}@example.com", email=f"{name}@example.com")
        return Store.objects.create(owner=owner, name=name.title(), slug=name)

    def auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def call(self, method, path, data=None, user=None):
        kwargs = self.auth(user or self.buyer)
        if data is not None:
            kwargs.update(data=json.dumps(data), content_type="application/json")
        return getattr(self.client, method)(path, **kwargs)

    def start(self, items, **delivery):
        with mock.patch("orders.paystack.initialize", return_value="https://checkout.paystack.com/abc") as init:
            res = self.call("post", "/api/checkout/", {"items": items, **DELIVERY, **delivery})
        self.initialize = init
        return res

    def pay(self, reference, **paystack_overrides):
        checkout = Checkout.objects.get(reference=reference)
        with mock.patch("orders.paystack.verify", return_value=paystack_says(checkout, **paystack_overrides)):
            return self.call("post", f"/api/checkout/{reference}/verify/")

    def buy(self, items):
        """Start a checkout and pay for it. Returns the checkout."""
        reference = self.start(items).json()["reference"]
        self.pay(reference)
        return Checkout.objects.get(reference=reference)


class CheckoutTests(OrderTestCase):
    def test_cart_becomes_one_order_per_seller(self):
        res = self.start([
            {"product": self.cake.id, "quantity": 1},
            {"product": self.pie.id, "quantity": 2},
            {"product": self.yam.id, "quantity": 3},
        ])
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["payment_url"], "https://checkout.paystack.com/abc")
        checkout = Checkout.objects.get(reference=res.json()["reference"])
        self.assertEqual(checkout.total, 15000 + 2 * 4000 + 3 * 2000)
        self.assertEqual(checkout.delivery_phone, "08031234567")  # tidied
        self.assertEqual(checkout.delivery_area, "Yaba, Lagos")
        subtotals = {o.store.slug: o.subtotal for o in checkout.orders.all()}
        self.assertEqual(subtotals, {"ada": 23000, "tobi": 6000})
        # Paystack was asked for the right amount, in kobo, for this buyer.
        kwargs = self.initialize.call_args.kwargs
        self.assertEqual((kwargs["amount_naira"], kwargs["email"]), (29000, "kemi@example.com"))
        self.assertEqual(kwargs["callback_url"], "http://localhost:5173/checkout/complete")

    def test_prices_come_from_the_database_not_the_browser(self):
        res = self.start([{"product": self.cake.id, "quantity": 1, "price": 1}])
        self.assertEqual(Checkout.objects.get(reference=res.json()["reference"]).total, 15000)

    def test_stock_is_not_taken_until_paid(self):
        self.start([{"product": self.cake.id, "quantity": 3}])
        self.cake.refresh_from_db()
        self.assertEqual(self.cake.stock, 3)

    def test_problems_are_refused(self):
        hidden = Product.objects.create(store=self.ada, name="Old", price=100, stock=5, is_active=False)
        cases = [
            ([{"product": self.cake.id, "quantity": 4}], "only 3 left"),
            ([{"product": hidden.id, "quantity": 1}], "no longer for sale"),
            ([{"product": 99999, "quantity": 1}], "no longer for sale"),
        ]
        for items, message in cases:
            with self.subTest(message=message):
                res = self.start(items)
                self.assertEqual(res.status_code, 400)
                self.assertIn(message, res.json()["detail"])
        self.assertEqual(Checkout.objects.count(), 0)

    def test_cant_buy_from_your_own_store(self):
        res = self.call("post", "/api/checkout/",
                        {"items": [{"product": self.cake.id, "quantity": 1}], **DELIVERY}, user=self.ada.owner)
        self.assertEqual(res.status_code, 400)

    def test_delivery_details_are_checked(self):
        res = self.start([{"product": self.cake.id, "quantity": 1}],
                         delivery_phone="12345", delivery_area="Atlantis", delivery_address="here")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(set(res.json()), {"delivery_phone", "delivery_area", "delivery_address"})

    def test_needs_login(self):
        res = self.client.post("/api/checkout/", {}, content_type="application/json")
        self.assertEqual(res.status_code, 401)

    @override_settings(PAYSTACK_SECRET_KEY="")
    def test_not_set_up_says_so(self):
        self.assertEqual(self.start([{"product": self.cake.id, "quantity": 1}]).status_code, 503)


class PaymentTests(OrderTestCase):
    def test_paying_marks_orders_paid_and_takes_stock(self):
        reference = self.start([{"product": self.cake.id, "quantity": 2},
                                {"product": self.yam.id, "quantity": 1}]).json()["reference"]
        res = self.pay(reference)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "paid")
        self.assertEqual({o["status"] for o in res.json()["orders"]}, {"paid"})
        self.cake.refresh_from_db()
        self.yam.refresh_from_db()
        self.assertEqual((self.cake.stock, self.yam.stock), (1, 4))

    def test_confirming_twice_takes_stock_once(self):
        reference = self.start([{"product": self.cake.id, "quantity": 2}]).json()["reference"]
        self.pay(reference)
        self.pay(reference)
        self.cake.refresh_from_db()
        self.assertEqual(self.cake.stock, 1)

    def test_wrong_amount_is_never_marked_paid(self):
        reference = self.start([{"product": self.cake.id, "quantity": 1}]).json()["reference"]
        res = self.pay(reference, amount=100)  # someone paid ₦1 instead of ₦15,000
        self.assertEqual(res.json()["status"], "failed")
        self.cake.refresh_from_db()
        self.assertEqual(self.cake.stock, 3)

    def test_failed_payment(self):
        reference = self.start([{"product": self.cake.id, "quantity": 1}]).json()["reference"]
        self.assertEqual(self.pay(reference, status="failed").json()["status"], "failed")
        self.assertEqual(self.call("get", "/api/orders/").json(), [])  # unpaid orders aren't listed

    def test_still_pending_changes_nothing(self):
        reference = self.start([{"product": self.cake.id, "quantity": 1}]).json()["reference"]
        self.assertEqual(self.pay(reference, status="ongoing").json()["status"], "awaiting_payment")

    def test_sold_out_while_paying_is_flagged_for_the_seller(self):
        reference = self.start([{"product": self.cake.id, "quantity": 3}]).json()["reference"]
        Product.objects.filter(pk=self.cake.pk).update(stock=1)  # someone else bought 2 meanwhile
        self.pay(reference)
        order = Order.objects.get(checkout__reference=reference)
        self.assertEqual(order.status, Order.PAID)
        self.assertTrue(order.stock_problem)
        self.cake.refresh_from_db()
        self.assertEqual(self.cake.stock, 0)

    def test_someone_elses_checkout_is_404(self):
        reference = self.start([{"product": self.cake.id, "quantity": 1}]).json()["reference"]
        other = User.objects.create(username="other@example.com")
        res = self.call("post", f"/api/checkout/{reference}/verify/", user=other)
        self.assertEqual(res.status_code, 404)


class WebhookTests(OrderTestCase):
    def send(self, event, secret=SECRET):
        raw = json.dumps(event).encode()
        signature = hmac.new(secret.encode(), raw, hashlib.sha512).hexdigest()
        return self.client.post("/api/paystack/webhook/", raw, content_type="application/json",
                                HTTP_X_PAYSTACK_SIGNATURE=signature)

    def test_signed_webhook_confirms_payment(self):
        checkout = Checkout.objects.get(reference=self.start(
            [{"product": self.cake.id, "quantity": 1}]).json()["reference"])
        res = self.send({"event": "charge.success", "data": paystack_says(checkout)})
        self.assertEqual(res.status_code, 200)
        checkout.refresh_from_db()
        self.assertEqual(checkout.status, Checkout.PAID)

    def test_forged_webhook_is_refused(self):
        checkout = Checkout.objects.get(reference=self.start(
            [{"product": self.cake.id, "quantity": 1}]).json()["reference"])
        res = self.send({"event": "charge.success", "data": paystack_says(checkout)}, secret="wrong")
        self.assertEqual(res.status_code, 401)
        checkout.refresh_from_db()
        self.assertEqual(checkout.status, Checkout.AWAITING_PAYMENT)

    def test_unknown_reference_is_ignored(self):
        res = self.send({"event": "charge.success", "data": {"reference": "nope", "status": "success"}})
        self.assertEqual(res.status_code, 200)


class AfterPaymentTests(OrderTestCase):
    def setUp(self):
        super().setUp()
        self.checkout = self.buy([{"product": self.cake.id, "quantity": 1},
                                  {"product": self.yam.id, "quantity": 1}])
        self.ada_order = self.checkout.orders.get(store=self.ada)

    def test_buyer_sees_their_orders(self):
        orders = self.call("get", "/api/orders/").json()
        self.assertEqual({o["store_slug"] for o in orders}, {"ada", "tobi"})
        self.assertEqual(self.call("get", "/api/orders/",
                                   user=User.objects.create(username="x")).json(), [])

    def test_seller_sees_only_their_orders_with_delivery_details(self):
        orders = self.call("get", "/api/my-store/orders/", user=self.ada.owner).json()
        self.assertEqual(len(orders), 1)
        self.assertEqual(orders[0]["items"][0]["name"], "Cake")
        self.assertEqual(orders[0]["delivery"]["phone"], "08031234567")

    def test_seller_dispatches_then_buyer_receives_and_rates(self):
        url = f"/api/my-store/orders/{self.ada_order.id}/"
        res = self.call("patch", url, {"status": "dispatched"}, user=self.ada.owner)
        self.assertEqual(res.json()["status"], "dispatched")
        # Can't rate before receiving.
        rate = f"/api/orders/{self.ada_order.id}/rating/"
        self.assertEqual(self.call("post", rate, {"service": 5, "product": 5}).status_code, 400)
        self.assertEqual(self.call("post", f"/api/orders/{self.ada_order.id}/received/").json()["status"],
                         "delivered")
        res = self.call("post", rate, {"service": 5, "product": 4, "comment": "Lovely cake"})
        self.assertEqual(res.status_code, 201)
        rating = Rating.objects.get()
        self.assertEqual((rating.store, rating.order), (self.ada, self.ada_order))
        # Once per order.
        self.assertEqual(self.call("post", rate, {"service": 1, "product": 1}).status_code, 400)
        rated = {o["store_slug"]: o["rated"] for o in self.call("get", "/api/orders/").json()}
        self.assertEqual(rated, {"ada": True, "tobi": False})

    def test_seller_cant_skip_or_reverse_steps(self):
        url = f"/api/my-store/orders/{self.ada_order.id}/"
        self.assertEqual(self.call("patch", url, {"status": "delivered"}, user=self.ada.owner).status_code, 400)
        self.call("patch", url, {"status": "cancelled"}, user=self.ada.owner)
        self.assertEqual(self.call("patch", url, {"status": "dispatched"}, user=self.ada.owner).status_code, 400)

    def test_others_cant_touch_the_order(self):
        url = f"/api/my-store/orders/{self.ada_order.id}/"
        self.assertEqual(self.call("patch", url, {"status": "dispatched"}, user=self.tobi.owner).status_code, 404)
        stranger = User.objects.create(username="stranger")
        self.assertEqual(self.call("post", f"/api/orders/{self.ada_order.id}/received/", user=stranger).status_code, 404)

    def test_ordered_product_cant_be_deleted(self):
        res = self.call("delete", f"/api/my-store/products/{self.cake.id}/", user=self.ada.owner)
        self.assertEqual(res.status_code, 400)
        self.assertIn("Hide it instead", res.json()["detail"])
        self.assertTrue(Product.objects.filter(pk=self.cake.pk).exists())
