"""A seller's income: totals, month by month, and product by product.

Counts orders that were paid and not cancelled (paid, on its way,
delivered), the same ones as the "sold" counts buyers see. Months follow
Nigerian time (a sale at 00:30 on 1 December in Lagos is December's).

Each order's earnings (subtotal minus commission) are shared out between
its items by value, with any leftover naira on the last item, so the
product table adds up exactly to the totals.
"""

from collections import defaultdict
from zoneinfo import ZoneInfo

from django.utils import timezone

from .models import Order

LAGOS = ZoneInfo("Africa/Lagos")
COUNTED = [Order.PAID, Order.DISPATCHED, Order.DELIVERED]


def month_of(order):
    when = order.checkout.paid_at or order.created_at
    return timezone.localtime(when, LAGOS).strftime("%Y-%m")


def item_earnings(order):
    """[(item, earnings)] for one order, adding up exactly to order.seller_amount."""
    items = list(order.items.all())
    if not items:
        return []
    shares, given = [], 0
    for item in items[:-1]:
        share = (item.price * item.quantity * order.seller_amount) // order.subtotal if order.subtotal else 0
        shares.append((item, share))
        given += share
    shares.append((items[-1], order.seller_amount - given))
    return shares


def _blank_totals():
    return {"orders": 0, "units": 0, "sales": 0, "fees": 0, "earnings": 0,
            "paid_out": 0, "on_the_way": 0, "held": 0, "waiting_for_account": 0}


def _add(totals, order, units):
    totals["orders"] += 1
    totals["units"] += units
    totals["sales"] += order.subtotal
    totals["fees"] += order.commission
    totals["earnings"] += order.seller_amount
    bucket = {
        Order.PAID_OUT: "paid_out",
        Order.PROCESSING: "on_the_way",
        Order.NEEDS_ACCOUNT: "waiting_for_account",
    }.get(order.payout_status, "held")  # HELD, and FAILED (being retried)
    totals[bucket] += order.seller_amount


def income_report(store, month=None):
    orders = (
        Order.objects.filter(store=store, status__in=COUNTED)
        .select_related("checkout")
        .prefetch_related("items__product")
    )

    by_month = defaultdict(_blank_totals)
    summary = _blank_totals()
    products = {}

    for order in orders:
        key = month_of(order)
        units = sum(item.quantity for item in order.items.all())
        _add(by_month[key], order, units)
        if month and key != month:
            continue
        _add(summary, order, units)
        for item, earned in item_earnings(order):
            row = products.setdefault(item.product_id, {
                "product": item.product_id,
                # The product's current name (it may have been renamed since)
                "name": item.product.name if item.product else item.name,
                "is_active": item.product.is_active if item.product else False,
                "units": 0, "sales": 0, "earnings": 0,
            })
            row["units"] += item.quantity
            row["sales"] += item.price * item.quantity
            row["earnings"] += earned

    product_rows = sorted(products.values(), key=lambda r: (-r["units"], r["name"].lower()))
    for row in product_rows:
        row["average_price"] = round(row["sales"] / row["units"]) if row["units"] else 0

    return {
        "month": month,
        "summary": summary,
        # Newest month first
        "monthly": [{"month": key, **totals} for key, totals in sorted(by_month.items(), reverse=True)],
        "products": product_rows,
    }
