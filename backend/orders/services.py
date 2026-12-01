"""The steps of buying, kept apart from the views so they're easy to test.

    start_checkout()  cart -> Checkout + one Order per seller (awaiting payment)
    confirm_payment() Paystack says it's paid -> mark paid, take the stock

confirm_payment() can be reached twice for one payment (the buyer's
browser coming back, and Paystack's webhook), so it's safe to run again:
the second time it sees the checkout is already paid and does nothing.
"""

import uuid
from collections import defaultdict

from django.db import transaction
from django.utils import timezone

from store.models import Product
from store.trust import order_problems

from .models import Checkout, Order, OrderItem
from .fraud import flag_self_dealing, new_delivery_code
from .payouts import set_amounts


class CheckoutProblem(Exception):
    """Something in the cart can't be bought as it is. The message says what."""


def start_checkout(buyer, items, delivery):
    """items: [{"product": id, "quantity": n}, ...]   delivery: validated dict.

    Prices and stock always come from the database, never from what the
    browser sent, so nobody can change a price in their cart.
    """
    wanted = defaultdict(int)
    for item in items:
        wanted[item["product"]] += item["quantity"]

    products = Product.objects.select_related("store").filter(id__in=wanted, is_active=True)
    products = {p.id: p for p in products}

    problems = []
    for product_id, quantity in wanted.items():
        product = products.get(product_id)
        if product is None or product.store.is_demo:  # sandbox stores never sell
            problems.append("An item in your cart is no longer for sale.")
        elif product.store.is_sample:
            problems.append(f"{product.name} is from a sample store, which shows how the shop works but doesn't sell.")
        elif product.store.owner_id == buyer.id:
            problems.append(f"{product.name} is from your own store.")
        elif product.stock < quantity:
            left = f"only {product.stock} left" if product.stock else "sold out"
            problems.append(f"{product.name}: {left}.")
    if problems:
        raise CheckoutProblem(" ".join(problems))

    # Group by seller: one order each.
    by_store = defaultdict(list)
    for product_id, quantity in wanted.items():
        product = products[product_id]
        by_store[product.store].append((product, quantity))

    # New sellers have limits on order size and how many orders they juggle
    # (store/trust.py). The messages are written for the buyer.
    for store, lines in by_store.items():
        problems += order_problems(store, sum(p.price * q for p, q in lines))
    if problems:
        raise CheckoutProblem(" ".join(problems))

    with transaction.atomic():
        checkout = Checkout.objects.create(
            buyer=buyer,
            reference=f"mkt_{uuid.uuid4().hex[:24]}",
            total=sum(p.price * q for lines in by_store.values() for p, q in lines),
            **delivery,
        )
        for store, lines in by_store.items():
            order = Order.objects.create(
                checkout=checkout, store=store, subtotal=sum(p.price * q for p, q in lines)
            )
            OrderItem.objects.bulk_create(
                OrderItem(
                    order=order, product=p, name=p.name, price=p.price,
                    pack_size=p.pack_size, pack_unit=p.pack_unit, quantity=q,
                )
                for p, q in lines
            )
        # Commission and each seller's share (paid out after delivery)
        set_amounts(checkout.orders.all())
        for order in checkout.orders.select_related("store", "checkout"):
            flag_self_dealing(order)  # a seller buying from themselves?
    return checkout


def confirm_payment(checkout, paystack_data):
    """Mark the checkout paid if Paystack's details match it exactly.

    paystack_data is what Paystack says about the payment (from verify()
    or a signed webhook). Returns the checkout, updated.
    """
    with transaction.atomic():
        # Lock the row, so the webhook and the browser can't both do this at once.
        checkout = Checkout.objects.select_for_update().get(pk=checkout.pk)
        if checkout.status == Checkout.PAID:
            return checkout  # already done

        status = paystack_data.get("status")
        right_amount = (
            paystack_data.get("amount") == checkout.total * 100
            and paystack_data.get("currency", "NGN") == "NGN"
            and paystack_data.get("reference") == checkout.reference
        )
        if status != "success":
            if status in ("failed", "abandoned", "reversed"):
                checkout.status = Checkout.FAILED
                checkout.save(update_fields=["status"])
            return checkout  # "ongoing" / "pending": nothing to do yet
        if not right_amount:
            # Paid, but not what we asked for. Never mark it paid; someone
            # needs to look at it in the Paystack dashboard.
            checkout.status = Checkout.FAILED
            checkout.save(update_fields=["status"])
            return checkout

        checkout.status = Checkout.PAID
        checkout.paid_at = timezone.now()
        checkout.save(update_fields=["status", "paid_at"])

        for order in checkout.orders.prefetch_related("items"):
            order.status = Order.PAID
            order.payout_status = Order.HELD  # until the buyer confirms delivery
            order.delivery_code = new_delivery_code()  # the buyer's proof-of-delivery code
            for item in order.items.all():
                product = Product.objects.select_for_update().get(pk=item.product_id)
                if product.stock < item.quantity:
                    order.stock_problem = True  # tell the seller; they'll sort it out
                product.stock = max(0, product.stock - item.quantity)
                product.save(update_fields=["stock"])
            order.save(update_fields=["status", "payout_status", "delivery_code", "stock_problem", "updated_at"])
    return checkout
