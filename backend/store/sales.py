"""How many of each product, and each store's products, have sold.

"Sold" = packs in orders that were paid and not cancelled: paid, on its
way, or delivered. Orders never paid for don't count, nor do cancelled ones.

A store's total is exactly the sum of its products' counts, so buyers see
numbers that add up. (Hidden products' sales still count in the total;
the store page shows them as "items no longer listed".)

These are database subqueries, added to a list of products or stores in
one go (not one query per product).
"""

from django.db.models import IntegerField, OuterRef, Subquery, Sum
from django.db.models.functions import Coalesce

SOLD_STATUSES = ["paid", "dispatched", "delivered"]  # orders.models.Order statuses


def _sold_items():
    from orders.models import OrderItem  # here, not at the top: orders imports store

    # Self-dealing orders (a seller buying from themselves) don't count.
    return OrderItem.objects.filter(order__status__in=SOLD_STATUSES, order__suspicious=False)


def _total(items, group_by):
    total = items.values(group_by).annotate(total=Sum("quantity")).values("total")
    return Coalesce(Subquery(total, output_field=IntegerField()), 0)


def product_sold_count():
    """Use in .annotate(sold_count=product_sold_count()) on products."""
    return _total(_sold_items().filter(product=OuterRef("pk")), "product")


def store_sold_count():
    """Use in .annotate(sold_count=store_sold_count()) on stores."""
    return _total(_sold_items().filter(order__store=OuterRef("pk")), "order__store")


def unlisted_sold_count(store):
    """Sold, but the product is now hidden: so the store page still adds up."""
    return _sold_items().filter(order__store=store, product__is_active=False).aggregate(
        total=Sum("quantity")
    )["total"] or 0
