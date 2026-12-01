from django.contrib import admin

from . import trust
from .models import Category, Product, Rating, Store


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    list_display = [
        "name", "owner", "location", "is_sample", "is_demo", "limits_override", "trusted_since", "created_at",
    ]
    list_filter = ["is_sample", "is_demo", "limits_override"]
    prepopulated_fields = {"slug": ["name"]}  # auto-fill slug from name
    search_fields = ["name"]
    readonly_fields = ["standing", "trusted_since"]

    @admin.display(description="New-seller limits, right now")
    def standing(self, store):
        if not store.pk:
            return "-"
        s = trust.standing(store)
        stars = f"{s.average:.1f}★" if s.average is not None else "no ratings"
        return (
            f"{'Trusted' if s.trusted else 'Limited'}. {s.reason} "
            f"({s.delivered_orders} received orders, {s.ratings} ratings, {stars}, "
            f"{s.cancel_rate:.0%} cancelled.) Set 'New-seller limits' to override."
        )


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "slug"]
    prepopulated_fields = {"slug": ["name"]}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["name", "store", "category", "price", "stock", "pack_size", "pack_unit", "is_active"]
    list_filter = ["is_active", "category", "store"]
    search_fields = ["name"]


@admin.register(Rating)
class RatingAdmin(admin.ModelAdmin):
    list_display = ["store", "service", "product", "created_at"]
    list_filter = ["store", "service", "product"]
