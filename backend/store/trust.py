"""New-seller limits: what a seller can do until buyers have vouched for them.

A new store is "limited". It becomes "trusted" by itself once real
buyers have received orders and rated it well, and can lose that again:

    limited ──(5 received orders, 3+ ratings averaging 4.0+, ≤20% cancelled)──> trusted
    trusted ──(average below 3.5 from 5+ ratings, or >30% cancelled)─────────> limited

The bars to lose "trusted" are lower than the bars to earn it, so a seller
hovering around 4.0 stars doesn't flip back and forth every rating.

Only ratings attached to real orders count (not old sample ratings), and
only orders buyers confirmed they received.

Staff can override a store in the admin panel (Store.limits_override).
All numbers live here, so they're easy to tune.
"""

from dataclasses import dataclass, field

from django.db.models import Avg, Count, ExpressionWrapper, F, FloatField, Q
from django.utils import timezone

from .models import Store

# What a limited store may do
LIMITS = {
    "active_products": 10,  # showing to buyers at once (hidden ones don't count)
    "open_orders": 5,  # paid but not yet received by the buyer
    "order_value": 100_000,  # naira, one buyer's order from this store
}

# Earning "trusted"
EARN = {"delivered_orders": 5, "ratings": 3, "average": 4.0, "max_cancel_rate": 0.20}

# Losing it again
LOSE = {"min_ratings": 5, "average_below": 3.5, "cancel_rate_above": 0.30}

# The "New seller" badge shows until this many orders were received by buyers.
# (Separate from the limits above: see is_new_seller.)
NEW_SELLER_UNTIL = 5


@dataclass
class Standing:
    trusted: bool
    reason: str  # one line, for the seller's dashboard
    delivered_orders: int = 0
    cancelled_orders: int = 0
    ratings: int = 0
    average: float | None = None
    open_orders: int = 0
    active_products: int = 0
    limits: dict = field(default_factory=dict)  # empty when trusted

    @property
    def cancel_rate(self):
        finished = self.delivered_orders + self.cancelled_orders
        return self.cancelled_orders / finished if finished else 0.0


def _stats(store):
    from orders.models import Order  # here, not at the top: orders imports store

    # Self-dealing orders (orders/fraud.py) never count towards trust.
    orders = Order.objects.filter(store=store, suspicious=False).aggregate(
        delivered=Count("id", filter=Q(status=Order.DELIVERED)),
        cancelled=Count("id", filter=Q(status=Order.CANCELLED)),
        open=Count("id", filter=Q(status__in=[Order.PAID, Order.DISPATCHED])),
    )
    both_scores = ExpressionWrapper((F("service") + F("product")) / 2.0, output_field=FloatField())
    ratings = store.ratings.filter(order__isnull=False, order__suspicious=False).aggregate(
        count=Count("id"), average=Avg(both_scores)
    )
    return {
        "delivered_orders": orders["delivered"],
        "cancelled_orders": orders["cancelled"],
        "open_orders": orders["open"],
        "ratings": ratings["count"],
        "average": round(ratings["average"], 2) if ratings["average"] is not None else None,
        "active_products": store.products.filter(is_active=True).count(),
    }


def standing(store):
    """Work out where a store stands now (and update trusted_since)."""
    stats = _stats(store)
    s = Standing(trusted=False, reason="", **stats)

    if store.limits_override == Store.ALWAYS_TRUSTED:
        s.trusted, s.reason = True, "Trusted seller (set by our team)."
        return s
    if store.limits_override == Store.ALWAYS_LIMITED:
        s.limits, s.reason = dict(LIMITS), "New-seller limits apply (set by our team)."
        return s

    earns = (
        s.delivered_orders >= EARN["delivered_orders"]
        and s.ratings >= EARN["ratings"]
        and (s.average or 0) >= EARN["average"]
        and s.cancel_rate <= EARN["max_cancel_rate"]
    )
    loses = (
        (s.ratings >= LOSE["min_ratings"] and (s.average or 0) < LOSE["average_below"])
        or s.cancel_rate > LOSE["cancel_rate_above"]
    )

    if store.trusted_since and loses:
        Store.objects.filter(pk=store.pk).update(trusted_since=None)
        store.trusted_since = None
        s.reason = "Limits are back on: your ratings or cancellations fell below our standards."
    elif not store.trusted_since and earns:
        now = timezone.now()
        Store.objects.filter(pk=store.pk).update(trusted_since=now)
        store.trusted_since = now

    if store.trusted_since:
        s.trusted = True
        s.reason = s.reason or "Trusted seller: buyers rate you well."
    else:
        s.limits = dict(LIMITS)
        s.reason = s.reason or "New seller: limits apply until buyers have rated you well."
    return s


def is_new_seller(store):
    """For the "New seller" badge buyers see.

    It means NEW, nothing else: the seller hasn't yet had NEW_SELLER_UNTIL
    orders that buyers confirmed receiving. It doesn't depend on limits,
    ratings or staff overrides: a long-standing seller whose limits came
    back isn't "new" (their rating and sales count tell buyers the story),
    and a business staff marked "always trusted" is still new until it has
    actually sold here.
    """
    from orders.models import Order

    received = Order.objects.filter(store=store, status=Order.DELIVERED, suspicious=False).count()
    return received < NEW_SELLER_UNTIL


class LimitReached(Exception):
    """The message says what the limit is and what to do."""


def check_can_show_another_product(store):
    s = standing(store)
    if s.trusted:
        return
    limit = s.limits["active_products"]
    if s.active_products >= limit:
        raise LimitReached(
            f"New sellers can show up to {limit} products at a time. Hide one first, or save this "
            "one as hidden. The limit goes once buyers have rated you well."
        )


def order_problems(store, subtotal):
    """Why this store can't take an order of `subtotal` naira right now ([] if it can).
    Worded for the BUYER, who sees it at checkout."""
    s = standing(store)
    if s.trusted:
        return []
    problems = []
    if subtotal > s.limits["order_value"]:
        problems.append(
            f"{store.name} is a new seller and can take orders up to ₦{s.limits['order_value']:,} for now. "
            "Please reduce the amount from this seller."
        )
    if s.open_orders >= s.limits["open_orders"]:
        problems.append(
            f"{store.name} is a new seller and is busy with other orders right now. "
            "Please try again later, or remove their items for now."
        )
    return problems
