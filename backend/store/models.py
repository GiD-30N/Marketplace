from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Store(models.Model):
    """A seller's shop, e.g. "Ada's Cakes". One user can own one store."""

    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="store"
    )
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)  # used in the URL: /stores/ada-cakes
    description = models.TextField(blank=True)
    location = models.CharField(max_length=100, blank=True)  # shown to buyers: "Yaba, Lagos"
    # Where the store is on the map, used to work out "2.4 km away".
    # Blank means unknown: the store still shows, just without a distance.
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)

    # New-seller limits (see trust.py). Stores start limited and become
    # trusted automatically with good ratings; staff can override that.
    AUTO, ALWAYS_TRUSTED, ALWAYS_LIMITED = "auto", "trusted", "limited"
    LIMITS_OVERRIDES = [
        (AUTO, "Automatic (from orders and ratings)"),
        (ALWAYS_TRUSTED, "Always trusted (no limits)"),
        (ALWAYS_LIMITED, "Always limited"),
    ]
    limits_override = models.CharField(
        "new-seller limits", max_length=10, choices=LIMITS_OVERRIDES, default=AUTO
    )
    # When the store last earned "trusted" automatically. Cleared if it
    # falls below the bar again. Managed by trust.py, not by hand.
    trusted_since = models.DateTimeField(null=True, blank=True)

    # A sandbox store from "Try the seller side" (see demo.py). Only its own
    # visitor ever sees it, nobody can buy from it, and it's deleted after a day.
    is_demo = models.BooleanField(default=False)
    # One of the made-up example stores from `manage.py seed`, so the shop isn't
    # empty before real sellers join. Labelled "Sample store", and can't sell.
    is_sample = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


def visible_stores(user):
    """Stores this visitor may see: every real store, plus their own sandbox."""
    stores = Store.objects.all()
    if user is not None and user.is_authenticated:
        return stores.filter(models.Q(is_demo=False) | models.Q(owner=user))
    return stores.filter(is_demo=False)


class Category(models.Model):
    """A kind of product, e.g. "Food & Baking". Shown as the category menu."""

    name = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(unique=True)  # used in the URL: /?category=fashion

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class Product(models.Model):
    """Something a store sells."""

    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="products")
    # Optional: deleting a category leaves its products uncategorised, not deleted.
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="products"
    )
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    # Prices are stored in naira as whole numbers. Never use floats for money.
    price = models.PositiveIntegerField()
    # A link to the photo. Later, photos will be uploaded to Cloudinary,
    # and Cloudinary gives us this URL.
    image_url = models.URLField(blank=True)
    stock = models.PositiveIntegerField(default=0)  # how many packs are left
    # What one unit you buy contains, e.g. "Yam Tubers (set of 3)" has
    # pack_size=3, pack_unit="yam tubers". Buying 2 means 2 x 3 = 6 yam tubers.
    # Leave pack_size at 1 for things sold one by one.
    pack_size = models.PositiveIntegerField(default=1)
    pack_unit = models.CharField(max_length=40, blank=True)
    is_active = models.BooleanField(default=True)  # hide without deleting
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]  # newest first

    def __str__(self):
        return f"{self.name} ({self.store.name})"


class Rating(models.Model):
    """A buyer's rating of a store after buying from it.

    Two scores, each 1 to 5 stars:
      service: how the seller treated them (replies, delivery, packaging)
      product: how good the items were
    A store's rank in the sidebar comes from these (see Store ranking in views.py).

    Only a buyer can rate, once per order, after they've received it
    (POST /api/orders/<id>/rating/ in orders/views.py). Ratings made before
    orders existed (test data) have no order.
    """

    STARS = [MinValueValidator(1), MaxValueValidator(5)]

    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="ratings")
    # The order this rating is about. One rating per order.
    order = models.OneToOneField(
        "orders.Order", on_delete=models.SET_NULL, null=True, blank=True, related_name="rating"
    )
    service = models.PositiveSmallIntegerField(validators=STARS)
    product = models.PositiveSmallIntegerField(validators=STARS)
    comment = models.TextField(blank=True, max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]  # newest first

    def __str__(self):
        return f"{self.store.name}: service {self.service}, product {self.product}"
