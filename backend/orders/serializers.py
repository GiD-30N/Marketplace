"""Orders as JSON: what buyers send at checkout, and what buyers and
sellers see afterwards."""

import re

from rest_framework import serializers

from store.areas import AREAS

from .models import Checkout, Order, OrderItem

# Nigerian mobile numbers: 0803 123 4567, +234 803 123 4567, 234803...
NG_PHONE = re.compile(r"^(?:\+?234|0)([789][01]\d{8})$")


class CartLineSerializer(serializers.Serializer):
    product = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1, max_value=999)


class StartCheckoutSerializer(serializers.Serializer):
    """POST /api/checkout/: the cart and where to deliver it."""

    items = CartLineSerializer(many=True, allow_empty=False, max_length=100)
    delivery_name = serializers.CharField(max_length=150)
    delivery_phone = serializers.CharField(max_length=20)
    delivery_address = serializers.CharField(max_length=300)
    delivery_area = serializers.CharField(max_length=100)  # an area name, e.g. "Yaba"
    delivery_note = serializers.CharField(max_length=500, required=False, allow_blank=True)

    def validate_delivery_phone(self, phone):
        digits = re.sub(r"[\s\-()]", "", phone)
        match = NG_PHONE.match(digits)
        if not match:
            raise serializers.ValidationError("Enter a Nigerian phone number, like 0803 123 4567.")
        return "0" + match.group(1)  # one format for sellers: 08031234567

    def validate_delivery_area(self, name):
        for area in AREAS:
            if area["name"].lower() == name.strip().lower():
                return f"{area['name']}, {area['state']}"
        raise serializers.ValidationError("Pick your area from the list.")

    def validate_delivery_address(self, address):
        address = address.strip()
        if len(address) < 8:
            raise serializers.ValidationError("Add your full address, so the seller can find you.")
        return address


class OrderItemSerializer(serializers.ModelSerializer):
    line_total = serializers.IntegerField(read_only=True)

    class Meta:
        model = OrderItem
        fields = ["product", "name", "price", "quantity", "pack_size", "pack_unit", "line_total"]


class BuyerOrderSerializer(serializers.ModelSerializer):
    """An order as the buyer sees it (/orders)."""

    store_name = serializers.CharField(source="store.name")
    store_slug = serializers.CharField(source="store.slug")
    status_label = serializers.CharField(source="get_status_display")
    items = OrderItemSerializer(many=True)
    reference = serializers.CharField(source="checkout.reference")
    rated = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "id", "reference", "store_name", "store_slug", "subtotal", "status",
            "status_label", "items", "rated", "created_at",
            "problem_reported_at", "can_report_problem", "delivery_code", "delivered_with_code",
        ]

    can_report_problem = serializers.SerializerMethodField()

    delivery_code = serializers.SerializerMethodField()

    def get_can_report_problem(self, order):
        """Only while the order is on its way (not once delivery is confirmed)."""
        return (
            order.problem_reported_at is None
            and order.status in ("paid", "dispatched")
            and order.payout_status in ("held", "needs_account", "failed")
        )

    def get_delivery_code(self, order):
        """The buyer's code, only while it's useful. NEVER in the seller's view."""
        return order.delivery_code if order.status in ("paid", "dispatched") else None

    def get_rated(self, order):
        return hasattr(order, "rating")


class SellerOrderSerializer(serializers.ModelSerializer):
    """An order as the seller sees it (/dashboard/orders), with delivery details."""

    status_label = serializers.CharField(source="get_status_display")
    items = OrderItemSerializer(many=True)
    reference = serializers.CharField(source="checkout.reference")
    paid_at = serializers.DateTimeField(source="checkout.paid_at")
    delivery = serializers.SerializerMethodField()
    payout_status_label = serializers.CharField(source="get_payout_status_display")

    class Meta:
        model = Order
        fields = [
            "id", "reference", "subtotal", "status", "status_label", "stock_problem",
            "items", "delivery", "paid_at", "created_at",
            # What the seller gets: subtotal - commission, and how it reaches them
            "commission", "seller_amount", "payout_status", "payout_status_label", "paid_out_at",
            # The buyer said something went wrong (payout paused)
            "problem_reported_at", "problem_note", "delivered_with_code",
            # (no delivery_code here: the seller must get it from the buyer)
        ]

    def get_delivery(self, order):
        c = order.checkout
        return {
            "name": c.delivery_name,
            "phone": c.delivery_phone,
            "address": c.delivery_address,
            "area": c.delivery_area,
            "note": c.delivery_note,
        }


class CheckoutSerializer(serializers.ModelSerializer):
    """A whole checkout: shown on the "thank you" page after paying."""

    orders = BuyerOrderSerializer(many=True)

    class Meta:
        model = Checkout
        fields = ["reference", "status", "total", "orders", "paid_at", "created_at"]
