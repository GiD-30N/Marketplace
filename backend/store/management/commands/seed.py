"""Fill the database with sample categories, sellers, stores, products and ratings.

Run:  python manage.py seed
Safe to run more than once: it won't create duplicates.

Product photos are placeholders from placehold.co: a coloured box with the
product name written on it. Real photos will replace them once sellers can
upload to Cloudinary (see the roadmap in README.md).
"""

from urllib.parse import quote_plus

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from store.models import Category, Product, Rating, Store


def placeholder_image(text, background, color):
    """A 4:3 placeholder image URL with `text` written on it."""
    return f"https://placehold.co/800x600/{background}/{color}/png?text={quote_plus(text)}"


# What one pack contains, for products sold in packs: name -> (size, unit).
# Products not listed here are sold one by one.
PACKS = {
    "Red Velvet Cupcakes (box of 6)": (6, "cupcakes"),
    "Meat Pie (pack of 4)": (4, "meat pies"),
    "Ankara Print (6 yards)": (6, "yards"),
    "Swiss Lace (5 yards)": (5, "yards"),
    "Yam Tubers (set of 3)": (3, "yam tubers"),
}

# Each store has its own placeholder colours so they're easy to tell apart.
SAMPLE_DATA = [
    {
        "owner": "ada",
        "category": ("Food & Baking", "food-baking"),  # for all this store's products
        "colors": ("F6E3D4", "7A3E1D"),
        "store": {"name": "Ada's Cakes", "slug": "ada-cakes", "location": "Yaba, Lagos",
                  "latitude": 6.5095, "longitude": 3.3711,
                  "description": "Homemade cakes and pastries for every occasion."},
        "products": [
            ("Chocolate Cake (8 inch)", 15000, "Rich, moist chocolate cake.", 5),
            ("Red Velvet Cupcakes (box of 6)", 7500, "Soft cupcakes with cream cheese frosting.", 10),
            ("Meat Pie (pack of 4)", 4000, "Freshly baked every morning.", 20),
        ],
        "ratings": [  # (service, product, comment)
            (5, 5, "Cake arrived on time and tasted amazing."),
            (5, 4, "Lovely cupcakes, frosting was a bit sweet for me."),
            (4, 5, "Best meat pie in Yaba!"),
            (5, 5, ""),
            (4, 4, "Good, will order again."),
        ],
    },
    {
        "owner": "tobi",
        "category": ("Phones & Gadgets", "phones-gadgets"),  # for all this store's products
        "colors": ("DCE6F2", "1F3A5F"),
        "store": {"name": "Tobi Gadgets", "slug": "tobi-gadgets", "location": "Ikeja, Lagos",
                  "latitude": 6.6018, "longitude": 3.3515,
                  "description": "Phone accessories and small electronics."},
        "products": [
            ("Fast Charger (20W)", 6500, "USB-C fast charger with cable.", 15),
            ("Wireless Earbuds", 18000, "Bluetooth 5.3, 20h battery.", 8),
            ("Power Bank 20000mAh", 22000, "Charges a phone about 4 times.", 6),
        ],
        "ratings": [
            (3, 4, "Earbuds are fine but delivery took a week."),
            (2, 4, "Charger works, seller was slow to reply."),
            (4, 3, "Power bank is heavier than I expected."),
        ],
    },
    {
        "owner": "chioma",
        "category": ("Fashion & Fabrics", "fashion-fabrics"),  # for all this store's products
        "colors": ("F3DDE8", "7A1F4B"),
        "store": {"name": "Chioma Fabrics", "slug": "chioma-fabrics", "location": "Surulere, Lagos",
                  "latitude": 6.4969, "longitude": 3.3481,
                  "description": "Ankara, lace and aso-oke, sold by the yard or in bundles."},
        "products": [
            ("Ankara Print (6 yards)", 12000, "100% cotton wax print, bright colours that last.", 25),
            ("Swiss Lace (5 yards)", 35000, "Soft voile lace for owambe outfits.", 4),
            ("Aso-Oke Gele", 9500, "Hand-woven headtie, ready to tie.", 12),
        ],
        "ratings": [
            (5, 5, "Beautiful fabric, exactly like the picture."),
            (5, 5, "Chioma helped me pick colours for my aso-ebi."),
        ],
    },
    {
        "owner": "musa",
        "category": ("Fresh Produce", "fresh-produce"),  # for all this store's products
        "colors": ("E1EFD8", "2F5A1E"),
        "store": {"name": "Musa Farm Fresh", "slug": "musa-farm-fresh", "location": "Kubwa, Abuja",
                  "latitude": 9.1550, "longitude": 7.3220,
                  "description": "Fresh produce straight from our farm, delivered weekly."},
        "products": [
            ("Tomatoes (basket)", 8000, "Ripe Roma tomatoes, about 5kg.", 10),
            ("Yam Tubers (set of 3)", 9000, "Big, firm tubers good for pounding.", 12),
            ("Fresh Pepper Mix (1kg)", 3500, "Tatashe, shombo and rodo, washed and sorted.", 0),  # sold out
        ],
        "ratings": [],  # a new store with no ratings yet
    },
]


class Command(BaseCommand):
    help = "Add sample categories, sellers, stores, products (with placeholder photos) and ratings"

    def handle(self, *args, **options):
        User = get_user_model()
        for entry in SAMPLE_DATA:
            user, created = User.objects.get_or_create(username=entry["owner"])
            if created:
                user.set_unusable_password()  # sample sellers can't log in
                user.save()

            store, _ = Store.objects.get_or_create(
                slug=entry["store"]["slug"],
                defaults={**entry["store"], "owner": user, "is_sample": True},
            )
            # Stores seeded before the "Sample store" label existed: add it.
            if not store.is_sample:
                store.is_sample = True
                store.save(update_fields=["is_sample"])
            # Stores seeded before map locations existed: add them.
            if store.latitude is None:
                store.latitude = entry["store"]["latitude"]
                store.longitude = entry["store"]["longitude"]
                store.save(update_fields=["latitude", "longitude"])
            category_name, category_slug = entry["category"]
            category, _ = Category.objects.get_or_create(
                slug=category_slug, defaults={"name": category_name}
            )
            background, color = entry["colors"]
            for name, price, description, stock in entry["products"]:
                image_url = placeholder_image(name, background, color)
                pack_size, pack_unit = PACKS.get(name, (1, ""))
                product, created = Product.objects.get_or_create(
                    store=store, name=name,
                    defaults={"price": price, "description": description,
                              "stock": stock, "image_url": image_url,
                              "pack_size": pack_size, "pack_unit": pack_unit,
                              "category": category},
                )
                # Products seeded before categories existed: give them one.
                if not created and product.category is None:
                    product.category = category
                    product.save(update_fields=["category"])
                # Products seeded before pack sizes existed: fill them in,
                # unless someone already set a pack size in the admin.
                if not created and product.pack_size == 1 and not product.pack_unit and pack_size > 1:
                    product.pack_size, product.pack_unit = pack_size, pack_unit
                    product.save(update_fields=["pack_size", "pack_unit"])
                # Products seeded before placeholders existed have no photo.
                # Fill those in, but never overwrite a photo set in the admin.
                if not created and not product.image_url:
                    product.image_url = image_url
                    product.save(update_fields=["image_url"])

            # Sample ratings, only for stores that have none yet.
            if not store.ratings.exists():
                for service, product_stars, comment in entry["ratings"]:
                    Rating.objects.create(store=store, service=service,
                                          product=product_stars, comment=comment)
        self.stdout.write(self.style.SUCCESS("Sample data added."))
