"""Serializers turn model objects into JSON (and JSON back into objects)."""

from django.utils.text import slugify
from rest_framework import serializers

from .models import Category, Product, Rating, Store
from .ranking import store_score


def round1(value):
    """Round to 1 decimal place (4.666 -> 4.7). None stays None ("unknown")."""
    return round(value, 1) if value is not None else None


def overall(avg_service, avg_product, count):
    """The star average shown to buyers: both scores averaged."""
    if not count:
        return None
    return round1((avg_service + avg_product) / 2)


class StoreSerializer(serializers.ModelSerializer):
    # These come from with_ratings() and the views, not database columns.
    rating_count = serializers.IntegerField(read_only=True)
    avg_service = serializers.SerializerMethodField()
    avg_product = serializers.SerializerMethodField()
    avg_overall = serializers.SerializerMethodField()
    # Only filled in when the buyer's location was sent (?lat=..&lng=..)
    distance_km = serializers.SerializerMethodField()
    # True/False on a single store's page (the "New seller" badge); null in lists
    is_new_seller = serializers.SerializerMethodField()
    # Packs sold (paid, not cancelled), from with_ratings(); = sum of its products' sold_count
    sold_count = serializers.IntegerField(read_only=True, default=0)
    # On a single store's page: how many of sold_count are products no longer listed
    unlisted_sold_count = serializers.SerializerMethodField()
    # The fair weighted rating (ranking.rating_score), before any lift for
    # stores the buyer visits often.
    rating_score = serializers.SerializerMethodField()

    class Meta:
        model = Store
        fields = [
            "id", "name", "slug", "description", "location", "latitude", "longitude",
            "rating_count", "avg_service", "avg_product", "avg_overall", "distance_km",
            "is_new_seller", "sold_count", "unlisted_sold_count", "rating_score", "is_demo", "is_sample",
        ]

    def get_rating_score(self, store):
        if not hasattr(store, "rating_count"):  # not from with_ratings()
            return None
        return round(store_score(store), 3)

    def get_is_new_seller(self, store):
        return getattr(store, "is_new_seller", None)

    def get_unlisted_sold_count(self, store):
        return getattr(store, "unlisted_sold_count", None)

    def get_avg_service(self, store):
        return round1(store.avg_service)

    def get_avg_product(self, store):
        return round1(store.avg_product)

    def get_avg_overall(self, store):
        return overall(store.avg_service, store.avg_product, store.rating_count)

    def get_distance_km(self, store):
        return round1(getattr(store, "distance_km", None))



class SellerProductSerializer(serializers.ModelSerializer):
    """A product as its seller sees and edits it (seller dashboard).

    Unlike ProductSerializer (what buyers see), this includes hidden
    products and accepts changes. The store is never taken from what the
    browser sends: it's always the logged-in seller's own store (views.py).
    """

    category_name = serializers.CharField(source="category.name", read_only=True, default=None)

    class Meta:
        model = Product
        fields = [
            "id", "name", "description", "price", "image_url", "stock",
            "pack_size", "pack_unit", "category", "category_name", "is_active",
            "created_at",
        ]
        read_only_fields = ["created_at"]

    def validate_name(self, name):
        name = name.strip()
        if not name:
            raise serializers.ValidationError("Give the product a name.")
        return name

    def validate_price(self, price):
        # Whole naira. 0 would mean "free", which is almost always a typo.
        if price < 1:
            raise serializers.ValidationError("The price must be at least ₦1.")
        return price

    def validate_pack_size(self, size):
        if size < 1:
            raise serializers.ValidationError("A pack has at least 1 item.")
        return size

    def validate_pack_unit(self, unit):
        return unit.strip()


def unique_slug(name):
    """"Ada's Cakes" -> "adas-cakes", or "adas-cakes-2" if that's taken."""
    base = slugify(name)[:45]
    slug, n = base, 2
    while Store.objects.filter(slug=slug).exists():
        slug, n = f"{base}-{n}", n + 1
    return slug


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug"]


class ProductSerializer(serializers.ModelSerializer):
    # Include store details so a product card can show "Ada's Cakes ★ 4.6 · 2.4 km"
    store_name = serializers.CharField(source="store.name", read_only=True)
    store_slug = serializers.CharField(source="store.slug", read_only=True)
    store_location = serializers.CharField(source="store.location", read_only=True)
    store_is_demo = serializers.BooleanField(source="store.is_demo", read_only=True)  # the "Demo" badge
    store_is_sample = serializers.BooleanField(source="store.is_sample", read_only=True)  # "Sample store"
    store_rating = serializers.SerializerMethodField()
    store_is_new = serializers.SerializerMethodField()
    # Packs of this product sold (paid, not cancelled), from with_store_info()
    sold_count = serializers.IntegerField(read_only=True, default=0)
    distance_km = serializers.SerializerMethodField()
    category_name = serializers.CharField(source="category.name", read_only=True, default=None)

    class Meta:
        model = Product
        fields = [
            "id", "name", "description", "price", "image_url", "stock",
            "pack_size", "pack_unit", "category", "category_name",
            "store", "store_name", "store_slug", "store_location",
            "store_rating", "distance_km", "store_is_new", "sold_count", "store_is_demo", "store_is_sample",
        ]

    # These two come from with_store_info() and add_distances() in views.py.
    def get_store_rating(self, product):
        return overall(
            getattr(product, "store_avg_service", None),
            getattr(product, "store_avg_product", None),
            getattr(product, "store_rating_count", 0),
        )

    def get_distance_km(self, product):
        return round1(getattr(product, "distance_km", None))

    # True/False on a product's own page (the "New seller" badge); null in lists
    def get_store_is_new(self, product):
        return getattr(product, "store_is_new", None)


class RatingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Rating
        fields = ["id", "service", "product", "comment", "created_at"]
        # The store comes from the URL, not from what the browser sends.
        read_only_fields = ["created_at"]
