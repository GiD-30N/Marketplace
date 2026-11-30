"""Automated tests. Run them with:   python manage.py test

Each test builds its own small, empty database, so your real data is safe.
"""

import os
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.authtoken.models import Token

from .models import Category, Product, Rating, Store
from . import trust
from .photos import clean_jpeg
from .ranking import buyer_visits, distance_km, rating_score, recommended_score, visit_boost

YABA = (6.5095, 3.3711)
IKEJA = (6.6018, 3.3515)
KUBWA = (9.1550, 7.3220)  # Abuja, ~500 km from Lagos


def make_store(slug, position=None, ratings=()):
    owner = get_user_model().objects.create(username=slug)
    lat, lng = position or (None, None)
    store = Store.objects.create(
        owner=owner, name=slug.title(), slug=slug, latitude=lat, longitude=lng
    )
    for service, product in ratings:
        Rating.objects.create(store=store, service=service, product=product)
    return store


def make_product(store, name, price=1000, stock=5, category=None):
    return Product.objects.create(
        store=store, name=name, price=price, stock=stock, category=category
    )


class RankingRulesTests(TestCase):
    def test_new_store_starts_at_three_stars(self):
        self.assertEqual(rating_score(None, None, 0), 3.0)

    def test_many_ratings_beat_one_perfect_rating(self):
        one_perfect = rating_score(5, 5, 1)
        many_great = rating_score(4.8, 4.8, 200)
        self.assertGreater(many_great, one_perfect)

    def test_distance_yaba_to_ikeja_is_about_10_km(self):
        self.assertAlmostEqual(distance_km(*YABA, *IKEJA), 10.5, delta=1)

    def test_close_and_good_beats_far_and_slightly_better(self):
        self.assertGreater(recommended_score(4.8, 3), recommended_score(4.9, 25))

    def test_bad_store_next_door_loses_to_good_store_nearby(self):
        self.assertGreater(recommended_score(4.7, 5), recommended_score(2.0, 0.5))

    def test_visit_boost_grows_slowly_up_to_one_star(self):
        self.assertEqual(visit_boost(0), 0)
        self.assertAlmostEqual(visit_boost(1), 0.25)
        self.assertAlmostEqual(visit_boost(7), 0.75)
        self.assertEqual(visit_boost(500), 1.0)

    def test_often_visited_good_store_passes_unvisited_better_one(self):
        self.assertGreater(4.2 + visit_boost(7), 4.8)

    def test_one_visit_does_not_lift_a_poor_store_over_a_great_one(self):
        self.assertLess(3.0 + visit_boost(1), 4.5)

    def test_visits_parameter_skips_junk_and_caps_days(self):
        visits = buyer_visits({"visits": "ada:3,bad,:4,tobi:x,musa:9999"})
        self.assertEqual(visits, {"ada": 3, "musa": 60})


class ProductListTests(TestCase):
    def setUp(self):
        food = Category.objects.create(name="Food", slug="food")
        self.near = make_store("near", YABA, ratings=[(4, 4)] * 6)
        self.far = make_store("far", KUBWA, ratings=[(5, 5)] * 6)
        self.unmapped = make_store("unmapped")  # no map location
        self.cake = make_product(self.near, "Cake", price=15000, category=food)
        self.yam = make_product(self.far, "Yam", price=9000)
        self.pie = make_product(self.unmapped, "Pie", price=4000, category=food)
        self.sold_out = make_product(self.near, "Bread", price=2000, stock=0)

    def names(self, query=""):
        response = self.client.get(f"/api/products/?{query}")
        self.assertEqual(response.status_code, 200)
        return [p["name"] for p in response.json()]

    def test_recommended_puts_nearby_store_first_and_sold_out_last(self):
        names = self.names(f"lat={YABA[0]}&lng={YABA[1]}")
        self.assertEqual(names[0], "Cake")  # 4 stars next door beats 5 stars in Abuja
        self.assertEqual(names[-1], "Bread")  # sold out

    def test_recommended_without_location_is_by_rating(self):
        self.assertEqual(self.names()[0], "Yam")  # the 5-star store

    def test_recommended_lifts_stores_the_buyer_visits_often(self):
        # near (4 stars) visited on 15 days beats far (5 stars), no location
        self.assertEqual(self.names("visits=near:15")[0], "Cake")

    def test_top_rated_ignores_visits(self):
        self.assertEqual(self.names("sort=top_rated&visits=near:15")[0], "Yam")

    def test_store_list_lifts_stores_the_buyer_visits_often(self):
        slugs = lambda q: [s["slug"] for s in self.client.get(f"/api/stores/?{q}").json()]
        self.assertEqual(slugs("")[0], "far")
        self.assertEqual(slugs("visits=near:15")[0], "near")

    def test_nearest_puts_stores_without_a_location_last(self):
        names = self.names(f"sort=nearest&lat={YABA[0]}&lng={YABA[1]}")
        self.assertEqual(names[-1], "Pie")

    def test_distance_is_included(self):
        product = self.client.get(f"/api/products/{self.yam.id}/?lat={YABA[0]}&lng={YABA[1]}").json()
        self.assertGreater(product["distance_km"], 400)

    def test_bad_coordinates_are_ignored(self):
        product = self.client.get(f"/api/products/{self.yam.id}/?lat=999&lng=abc").json()
        self.assertIsNone(product["distance_km"])

    def test_price_sorts(self):
        self.assertEqual(self.names("sort=price_low")[0], "Bread")
        self.assertEqual(self.names("sort=price_high")[0], "Cake")

    def test_filters(self):
        self.assertEqual(sorted(self.names("category=food")), ["Cake", "Pie"])
        self.assertNotIn("Bread", self.names("in_stock=1"))
        self.assertEqual(self.names("search=yam"), ["Yam"])

    def test_ids_filter_for_cart(self):
        names = self.names(f"ids={self.cake.id},{self.pie.id},junk")
        self.assertEqual(sorted(names), ["Cake", "Pie"])

    def test_hidden_products_are_not_listed(self):
        self.cake.is_active = False
        self.cake.save()
        self.assertNotIn("Cake", self.names())


class StoreTests(TestCase):
    def test_store_list_is_ranked_with_weighted_score(self):
        make_store("one-review", ratings=[(5, 5)])
        make_store("many-reviews", ratings=[(5, 4)] * 20)
        slugs = [s["slug"] for s in self.client.get("/api/stores/").json()]
        self.assertEqual(slugs, ["many-reviews", "one-review"])

    def test_store_detail_has_distance(self):
        make_store("near", IKEJA)
        store = self.client.get(f"/api/stores/near/?lat={YABA[0]}&lng={YABA[1]}").json()
        self.assertAlmostEqual(store["distance_km"], 10.5, delta=1)

    def test_areas_list(self):
        areas = self.client.get("/api/areas/").json()
        self.assertIn("Yaba", [a["name"] for a in areas])
        # Every one of the 36 states plus Abuja (FCT) has at least one area.
        self.assertEqual(len({a["state"] for a in areas}), 37)


class RatingTests(TestCase):
    """Ratings are added on orders now (see orders/tests.py); stores only list them."""

    def setUp(self):
        self.store = make_store("shop", ratings=[(5, 4)])

    def test_store_ratings_are_listed(self):
        ratings = self.client.get("/api/stores/shop/ratings/").json()
        self.assertEqual([(r["service"], r["product"]) for r in ratings], [(5, 4)])

    def test_anyone_can_no_longer_rate_a_store_directly(self):
        res = self.client.post("/api/stores/shop/ratings/", {"service": 5, "product": 5},
                               content_type="application/json")
        self.assertEqual(res.status_code, 405)  # "method not allowed"
        self.assertEqual(Rating.objects.count(), 1)

    def test_unknown_store_is_404(self):
        self.assertEqual(self.client.get("/api/stores/nope/ratings/").status_code, 404)


class SellerProductTests(TestCase):
    """The seller dashboard: a seller manages only their own products."""

    def setUp(self):
        self.ada = make_store("ada")
        self.tobi = make_store("tobi")
        self.ada_cake = make_product(self.ada, "Cake")
        self.tobi_shoe = make_product(self.tobi, "Shoe")
        self.food = Category.objects.create(name="Food", slug="food")

    def as_user(self, store):
        token, _ = Token.objects.get_or_create(user=store.owner)
        return {"HTTP_AUTHORIZATION": f"Token {token.key}"}

    def add(self, data, store=None):
        return self.client.post(
            "/api/my-store/products/", data, content_type="application/json",
            **self.as_user(store or self.ada),
        )

    def test_list_shows_only_own_products_including_hidden(self):
        hidden = make_product(self.ada, "Old Cake")
        hidden.is_active = False
        hidden.save()
        names = [p["name"] for p in self.client.get("/api/my-store/products/", **self.as_user(self.ada)).json()]
        self.assertEqual(sorted(names), ["Cake", "Old Cake"])

    def test_add_product_goes_to_own_store(self):
        # Even if the browser claims another store, it goes to the seller's own.
        res = self.add({"name": " Puff Puff ", "price": 500, "stock": 30, "pack_size": 10,
                        "pack_unit": "puffs", "category": self.food.id, "store": self.tobi.id})
        self.assertEqual(res.status_code, 201)
        product = Product.objects.get(id=res.json()["id"])
        self.assertEqual(product.store, self.ada)
        self.assertEqual(product.name, "Puff Puff")
        self.assertEqual(res.json()["category_name"], "Food")
        # Buyers can see it straight away.
        self.assertIn("Puff Puff", [p["name"] for p in self.client.get("/api/products/").json()])

    def test_bad_values_are_refused(self):
        res = self.add({"name": "  ", "price": 0, "pack_size": 0})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(set(res.json()), {"name", "price", "pack_size"})

    def test_edit_and_hide(self):
        url = f"/api/my-store/products/{self.ada_cake.id}/"
        res = self.client.patch(url, {"stock": 0, "is_active": False},
                                content_type="application/json", **self.as_user(self.ada))
        self.assertEqual(res.status_code, 200)
        self.ada_cake.refresh_from_db()
        self.assertEqual((self.ada_cake.stock, self.ada_cake.is_active), (0, False))
        self.assertNotIn("Cake", [p["name"] for p in self.client.get("/api/products/").json()])

    def test_cannot_touch_another_sellers_product(self):
        url = f"/api/my-store/products/{self.tobi_shoe.id}/"
        me = self.as_user(self.ada)
        self.assertEqual(self.client.get(url, **me).status_code, 404)
        self.assertEqual(self.client.patch(url, {"price": 1}, content_type="application/json", **me).status_code, 404)
        self.assertEqual(self.client.delete(url, **me).status_code, 404)
        self.tobi_shoe.refresh_from_db()
        self.assertEqual(self.tobi_shoe.price, 1000)

    def test_delete(self):
        res = self.client.delete(f"/api/my-store/products/{self.ada_cake.id}/", **self.as_user(self.ada))
        self.assertEqual(res.status_code, 204)
        self.assertFalse(Product.objects.filter(id=self.ada_cake.id).exists())

    def test_needs_login_and_a_store(self):
        self.assertEqual(self.client.get("/api/my-store/products/").status_code, 401)
        buyer = get_user_model().objects.create(username="buyer")
        token = Token.objects.create(user=buyer)
        res = self.client.get("/api/my-store/products/", HTTP_AUTHORIZATION=f"Token {token.key}")
        self.assertEqual(res.status_code, 404)


def segment(marker, payload):
    """One JPEG segment: FF, marker, 2-byte length (counting itself), payload."""
    return bytes([0xFF, marker]) + (len(payload) + 2).to_bytes(2, "big") + payload


def fake_jpeg(width=800, height=600, gps=True):
    """A tiny JPEG-shaped file, with hidden EXIF/GPS data if asked."""
    parts = [b"\xff\xd8", segment(0xE0, b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00")]
    if gps:
        parts.append(segment(0xE1, b"Exif\x00\x00 GPS 6.5095N 3.3711E iPhone"))
        parts.append(segment(0xFE, b"secret comment"))
    sof = b"\x08" + height.to_bytes(2, "big") + width.to_bytes(2, "big") + b"\x03" + b"\x01\x22\x00" * 3
    parts.append(segment(0xC0, sof))
    parts.append(segment(0xDA, b"\x03\x01\x00\x02\x11\x03\x11\x00\x3f\x00"))
    parts.append(b"\x12\x34\x56\x78 picture bytes \x9a")
    parts.append(b"\xff\xd9")
    return b"".join(parts)


class PhotoCleaningTests(TestCase):
    def test_hidden_data_is_removed_and_picture_kept(self):
        cleaned = clean_jpeg(fake_jpeg(gps=True))
        self.assertNotIn(b"GPS", cleaned)
        self.assertNotIn(b"Exif", cleaned)
        self.assertNotIn(b"secret comment", cleaned)
        self.assertIn(b"picture bytes", cleaned)
        self.assertTrue(cleaned.startswith(b"\xff\xd8") and cleaned.endswith(b"\xff\xd9"))
        # Cleaning a clean photo changes nothing.
        self.assertEqual(clean_jpeg(cleaned), cleaned)

    def test_extra_data_after_the_picture_is_dropped(self):
        self.assertNotIn(b"hidden zip", clean_jpeg(fake_jpeg() + b"hidden zip"))

    def test_not_a_jpeg_is_refused(self):
        for bad in [b"\x89PNG\r\n\x1a\n....", b"<script>alert(1)</script>", b"", b"\xff\xd8"]:
            with self.assertRaises(ValueError):
                clean_jpeg(bad)

    def test_cut_off_photo_is_refused(self):
        with self.assertRaises(ValueError):
            clean_jpeg(fake_jpeg()[:-2])  # no end marker

    def test_huge_dimensions_are_refused(self):
        with self.assertRaises(ValueError):
            clean_jpeg(fake_jpeg(width=50000, height=50000))


class PhotoUploadTests(TestCase):
    def setUp(self):
        self.media = tempfile.mkdtemp()  # don't fill the real media folder
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)
        self.store = make_store("ada")
        self.auth = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.store.owner).key}"}

    def upload(self, data, name="cake.jpg", **auth):
        with override_settings(MEDIA_ROOT=self.media):
            return self.client.post(
                "/api/my-store/photos/", {"photo": SimpleUploadedFile(name, data, "image/jpeg")},
                **(auth or self.auth),
            )

    def test_upload_saves_a_clean_photo_and_returns_its_url(self):
        res = self.upload(fake_jpeg(gps=True))
        self.assertEqual(res.status_code, 201)
        url = res.json()["url"]
        self.assertTrue(url.startswith("http://testserver/media/products/"))
        self.assertTrue(url.endswith(".jpg"))
        saved = os.path.join(self.media, url.split("/media/", 1)[1])
        with open(saved, "rb") as f:
            self.assertNotIn(b"GPS", f.read())

    def test_non_photo_is_refused(self):
        res = self.upload(b"<html>not a photo</html>", name="evil.jpg")
        self.assertEqual(res.status_code, 400)
        self.assertIn("photo", res.json())

    def test_needs_a_store(self):
        buyer = get_user_model().objects.create(username="buyer")
        token = Token.objects.create(user=buyer).key
        res = self.upload(fake_jpeg(), HTTP_AUTHORIZATION=f"Token {token}")
        self.assertEqual(res.status_code, 404)


class NewSellerLimitTests(TestCase):
    """New-seller limits and graduating to "trusted" (store/trust.py)."""

    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.store = make_store("ada")
        self.seller = {"HTTP_AUTHORIZATION": f"Token {Token.objects.create(user=self.store.owner).key}"}
        self.buyer = get_user_model().objects.create(username="kemi@example.com", email="kemi@example.com")

    # ---- helpers ----

    def order(self, status="delivered", rating=None):
        """An order from this store, optionally rated (service, product)."""
        from orders.models import Checkout, Order
        checkout = Checkout.objects.create(
            buyer=self.buyer, reference=f"ref{Checkout.objects.count()}", total=1000, status="paid",
            delivery_name="K", delivery_phone="08031234567", delivery_address="12 Some Street",
            delivery_area="Yaba, Lagos",
        )
        order = Order.objects.create(checkout=checkout, store=self.store, subtotal=1000, status=status)
        if rating:
            Rating.objects.create(store=self.store, order=order, service=rating[0], product=rating[1])
        return order

    def standing(self):
        self.store.refresh_from_db()
        return trust.standing(self.store)

    def add_product(self, **data):
        return self.client.post("/api/my-store/products/", {"name": "Thing", "price": 500, **data},
                                content_type="application/json", **self.seller)

    # ---- earning and losing trust ----

    def test_new_store_is_limited(self):
        s = self.standing()
        self.assertFalse(s.trusted)
        self.assertEqual(s.limits, trust.LIMITS)

    def test_earns_trust_with_enough_good_rated_orders(self):
        for _ in range(4):
            self.order(rating=(5, 4))
        self.assertFalse(self.standing().trusted)  # 4 received orders: not yet
        self.order()
        s = self.standing()
        self.assertTrue(s.trusted)
        self.assertEqual(s.limits, {})
        self.assertIsNotNone(self.store.trusted_since)

    def test_sample_ratings_without_orders_dont_count(self):
        for _ in range(5):
            self.order()  # received, but not rated
        for _ in range(10):
            Rating.objects.create(store=self.store, service=5, product=5)  # no order
        self.assertFalse(self.standing().trusted)

    def test_poor_ratings_or_many_cancellations_dont_earn_trust(self):
        for _ in range(5):
            self.order(rating=(3, 3))
        self.assertFalse(self.standing().trusted)  # average 3.0 < 4.0

    def test_too_many_cancellations_block_trust(self):
        for _ in range(5):
            self.order(rating=(5, 5))
        for _ in range(2):
            self.order(status="cancelled")  # 2 of 7 = 29% > 20%
        self.assertFalse(self.standing().trusted)

    def test_trust_is_lost_only_well_below_the_bar(self):
        for _ in range(5):
            self.order(rating=(5, 5))
        self.assertTrue(self.standing().trusted)
        self.order(rating=(3, 3))  # average now 4.67: still fine
        self.order(rating=(2, 2))
        self.assertTrue(self.standing().trusted)  # about 4.3: below 4.0 would still be fine
        for _ in range(4):
            self.order(rating=(1, 1))  # average drops below 3.5
        s = self.standing()
        self.assertFalse(s.trusted)
        self.assertIn("Limits are back on", s.reason)

    def test_staff_overrides(self):
        self.store.limits_override = Store.ALWAYS_TRUSTED
        self.store.save()
        self.assertTrue(self.standing().trusted)
        self.store.limits_override = Store.ALWAYS_LIMITED
        self.store.save()
        for _ in range(5):
            self.order(rating=(5, 5))
        self.assertFalse(self.standing().trusted)

    # ---- the limits themselves ----

    def test_product_limit_for_new_sellers(self):
        for i in range(trust.LIMITS["active_products"]):
            make_product(self.store, f"P{i}")
        res = self.add_product()
        self.assertEqual(res.status_code, 400)
        self.assertIn("up to 10 products", res.json()["is_active"][0])
        # Saving it hidden is fine...
        res = self.add_product(is_active=False)
        self.assertEqual(res.status_code, 201)
        # ...but showing it is the same limit.
        url = f"/api/my-store/products/{res.json()['id']}/"
        res = self.client.patch(url, {"is_active": True}, content_type="application/json", **self.seller)
        self.assertEqual(res.status_code, 400)

    def test_trusted_sellers_have_no_product_limit(self):
        self.store.limits_override = Store.ALWAYS_TRUSTED
        self.store.save()
        for i in range(trust.LIMITS["active_products"]):
            make_product(self.store, f"P{i}")
        self.assertEqual(self.add_product().status_code, 201)

    def test_order_limits_at_checkout(self):
        self.assertEqual(trust.order_problems(self.store, 100_000), [])
        problems = trust.order_problems(self.store, 100_001)
        self.assertIn("up to ₦100,000", problems[0])
        for _ in range(trust.LIMITS["open_orders"]):
            self.order(status="paid")
        self.assertIn("busy with other orders", trust.order_problems(self.store, 1000)[0])
        self.store.limits_override = Store.ALWAYS_TRUSTED
        self.store.save()
        self.assertEqual(trust.order_problems(self.store, 5_000_000), [])

    @override_settings(PAYSTACK_SECRET_KEY="sk_test_x")
    def test_checkout_refuses_an_order_over_the_limit(self):
        big = make_product(self.store, "Wedding Cake", price=150_000, stock=2)
        token = Token.objects.create(user=self.buyer).key
        res = self.client.post("/api/checkout/", {
            "items": [{"product": big.id, "quantity": 1}],
            "delivery_name": "Kemi", "delivery_phone": "08031234567",
            "delivery_address": "12 Some Street", "delivery_area": "Yaba",
        }, content_type="application/json", HTTP_AUTHORIZATION=f"Token {token}")
        self.assertEqual(res.status_code, 400)
        self.assertIn("new seller", res.json()["detail"])

    def is_new(self):
        return self.client.get("/api/stores/ada/").json()["is_new_seller"]

    def test_new_seller_badge_means_new_only(self):
        product = make_product(self.store, "Cake")
        self.assertTrue(self.is_new())
        self.assertTrue(self.client.get(f"/api/products/{product.id}/").json()["store_is_new"])
        # Staff trusting a business doesn't make it "not new": it hasn't sold here yet.
        self.store.limits_override = Store.ALWAYS_TRUSTED
        self.store.save()
        self.assertTrue(self.is_new())
        # 5 orders received by buyers, even badly rated: no longer new.
        for _ in range(5):
            self.order(rating=(1, 1))
        self.assertFalse(self.is_new())

    def test_seller_whose_limits_came_back_is_not_new(self):
        for _ in range(5):
            self.order(rating=(5, 5))
        self.assertTrue(self.standing().trusted)
        for _ in range(8):
            self.order(rating=(1, 1))
        self.assertFalse(self.standing().trusted)  # limits are back...
        self.assertFalse(self.is_new())  # ...but they're not a new seller


    def test_dashboard_standing(self):
        self.order(rating=(5, 4))
        make_product(self.store, "Cake")
        res = self.client.get("/api/my-store/standing/", **self.seller).json()
        self.assertFalse(res["trusted"])
        self.assertEqual(res["usage"], {"active_products": 1, "open_orders": 0})
        self.assertEqual(res["progress"][0], {"label": "Orders buyers received", "have": 1, "need": 5})
        self.assertEqual(res["progress"][2]["have"], 4.5)


class SoldCountTests(TestCase):
    """Sold counts per product, adding up to the store's total."""

    def setUp(self):
        from orders.models import Checkout
        self.store = make_store("ada")
        self.cake = make_product(self.store, "Cake")
        self.pie = make_product(self.store, "Pie")
        self.other = make_product(make_store("tobi"), "Yam")
        self.buyer = get_user_model().objects.create(username="kemi")
        self.Checkout = Checkout

    def sell(self, items, status="paid"):
        """items: [(product, quantity)] -> one order per store, with this status."""
        from orders.models import Order, OrderItem
        checkout = self.Checkout.objects.create(
            buyer=self.buyer, reference=f"r{self.Checkout.objects.count()}", total=1, status="paid",
            delivery_name="K", delivery_phone="08031234567", delivery_address="12 Some Street",
            delivery_area="Yaba, Lagos",
        )
        by_store = {}
        for product, qty in items:
            order = by_store.get(product.store_id) or Order.objects.create(
                checkout=checkout, store=product.store, subtotal=1, status=status)
            by_store[product.store_id] = order
            OrderItem.objects.create(order=order, product=product, name=product.name,
                                     price=product.price, quantity=qty)

    def product_counts(self, slug="ada"):
        return {p["name"]: p["sold_count"] for p in self.client.get(f"/api/stores/{slug}/products/").json()}

    def test_counts_add_up(self):
        self.sell([(self.cake, 2), (self.pie, 1)], status="paid")
        self.sell([(self.cake, 3)], status="delivered")
        self.sell([(self.pie, 4)], status="dispatched")
        self.sell([(self.other, 9)])
        counts = self.product_counts()
        self.assertEqual(counts, {"Cake": 5, "Pie": 5})
        store = self.client.get("/api/stores/ada/").json()
        self.assertEqual(store["sold_count"], sum(counts.values()))
        self.assertEqual(store["unlisted_sold_count"], 0)

    def test_unpaid_and_cancelled_orders_dont_count(self):
        self.sell([(self.cake, 5)], status="awaiting_payment")
        self.sell([(self.cake, 7)], status="cancelled")
        self.assertEqual(self.product_counts()["Cake"], 0)
        self.assertEqual(self.client.get("/api/stores/ada/").json()["sold_count"], 0)

    def test_hidden_products_still_count_and_are_shown_as_unlisted(self):
        self.sell([(self.cake, 2), (self.pie, 3)])
        self.pie.is_active = False
        self.pie.save()
        store = self.client.get("/api/stores/ada/").json()
        listed = sum(self.product_counts().values())
        self.assertEqual((store["sold_count"], listed, store["unlisted_sold_count"]), (5, 2, 3))

    def test_counts_in_lists_and_product_page(self):
        self.sell([(self.cake, 2)])
        stores = {s["slug"]: s["sold_count"] for s in self.client.get("/api/stores/").json()}
        self.assertEqual(stores, {"ada": 2, "tobi": 0})
        self.assertEqual(self.client.get(f"/api/products/{self.cake.id}/").json()["sold_count"], 2)
        listed = {p["name"]: p["sold_count"] for p in self.client.get("/api/products/").json()}
        self.assertEqual(listed["Cake"], 2)

    def test_ratings_dont_multiply_the_counts(self):
        # Rating rows and order rows are joined in one query: make sure
        # several ratings don't double-count sales.
        for _ in range(3):
            Rating.objects.create(store=self.store, service=5, product=5)
        self.sell([(self.cake, 2)])
        self.assertEqual(self.client.get("/api/stores/ada/").json()["sold_count"], 2)
        self.assertEqual(self.client.get(f"/api/products/{self.cake.id}/").json()["sold_count"], 2)
