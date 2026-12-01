"""Sample stores: the made-up example stores from `manage.py seed`."""

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from orders.services import CheckoutProblem, start_checkout

from .models import Store
from .test_demo import DELIVERY
from .tests import make_product, make_store


class SampleStoreTests(TestCase):
    def test_seeded_stores_are_marked_as_samples(self):
        call_command("seed", verbosity=0)
        self.assertTrue(Store.objects.exists())
        self.assertFalse(Store.objects.filter(is_sample=False).exists())

    def test_older_seeded_stores_get_marked_when_seed_runs_again(self):
        call_command("seed", verbosity=0)
        Store.objects.update(is_sample=False)  # as before the label existed
        call_command("seed", verbosity=0)
        self.assertFalse(Store.objects.filter(is_sample=False).exists())

    def test_the_label_reaches_the_shop(self):
        sample = make_store("ada-cakes")
        Store.objects.filter(pk=sample.pk).update(is_sample=True)
        product = make_product(sample, "Chocolate cake")
        self.assertTrue(self.client.get(f"/api/products/{product.id}/").json()["store_is_sample"])
        self.assertTrue(self.client.get("/api/stores/ada-cakes/").json()["is_sample"])

    def test_nobody_can_buy_from_a_sample_store(self):
        sample = make_store("ada-cakes")
        Store.objects.filter(pk=sample.pk).update(is_sample=True)
        product = make_product(sample, "Chocolate cake")
        buyer = get_user_model().objects.create(username="buyer", email="buyer@example.com")
        with self.assertRaisesMessage(CheckoutProblem, "sample store"):
            start_checkout(buyer, [{"product": product.id, "quantity": 1}], DELIVERY)

    def test_real_sellers_come_before_sample_stores(self):
        # The sample is better rated, but a real seller still comes first.
        sample = make_store("sample-shop", ratings=[(5, 5)] * 5)
        Store.objects.filter(pk=sample.pk).update(is_sample=True)
        real = make_store("real-shop")
        make_product(sample, "Sample cake")
        make_product(real, "Real cake")

        stores = [s["slug"] for s in self.client.get("/api/stores/").json()]
        self.assertEqual(stores, ["real-shop", "sample-shop"])
        products = [p["name"] for p in self.client.get("/api/products/").json()]
        self.assertEqual(products, ["Real cake", "Sample cake"])
