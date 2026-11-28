"""Checkouts, orders and what's in them.

One checkout = one Paystack payment for the whole cart.
It is split into one Order per seller, because each seller packs and
delivers their own items:

    Checkout  (buyer pays ₦19,000 once, with Paystack)
    ├── Order for Ada's Cakes    ₦15,000   ── OrderItem: Chocolate Cake × 1
    └── Order for Tobi's Farm    ₦4,000    ── OrderItem: Yam Tubers × 2

Items keep a copy of the name and price at the time of buying, so an
order still shows what was bought even if the seller edits the product.
Prices are whole naira, like everywhere else (Paystack wants kobo, so we
multiply by 100 only when talking to Paystack).
"""

from django.conf import settings
from django.db import models

from store.models import Product, Store


class Checkout(models.Model):
    """One payment by one buyer, covering one or more sellers' orders."""

    AWAITING_PAYMENT = "awaiting_payment"
    PAID = "paid"
    FAILED = "failed"
    STATUSES = [
        (AWAITING_PAYMENT, "Awaiting payment"),
        (PAID, "Paid"),
        (FAILED, "Payment failed"),
    ]

    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="checkouts"
    )
    # Our own ID for the payment, sent to Paystack and back: "mkt_3f9a..."
    reference = models.CharField(max_length=40, unique=True)
    total = models.PositiveIntegerField()  # naira, all orders together
    status = models.CharField(max_length=20, choices=STATUSES, default=AWAITING_PAYMENT)
    paid_at = models.DateTimeField(null=True, blank=True)
    # The buyer disputed the card payment with their bank (a "chargeback").
    # Paystack tells us by webhook; any payouts not yet sent are frozen.
    card_dispute_at = models.DateTimeField(null=True, blank=True)

    # Where to deliver. Sellers see these on their orders.
    delivery_name = models.CharField(max_length=150)
    delivery_phone = models.CharField(max_length=20)
    delivery_address = models.CharField(max_length=300)
    delivery_area = models.CharField(max_length=100)  # "Yaba, Lagos"
    delivery_note = models.CharField(max_length=500, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.reference} ({self.get_status_display()}, ₦{self.total:,})"


class Order(models.Model):
    """One seller's part of a checkout."""

    AWAITING_PAYMENT = "awaiting_payment"  # buyer hasn't paid yet
    PAID = "paid"  # paid: the seller should pack and send it
    DISPATCHED = "dispatched"  # the seller has sent it
    DELIVERED = "delivered"  # the buyer says they received it
    CANCELLED = "cancelled"  # the seller can't fulfil it (refund the buyer)
    STATUSES = [
        (AWAITING_PAYMENT, "Awaiting payment"),
        (PAID, "Paid"),
        (DISPATCHED, "On its way"),
        (DELIVERED, "Delivered"),
        (CANCELLED, "Cancelled"),
    ]

    checkout = models.ForeignKey(Checkout, on_delete=models.CASCADE, related_name="orders")
    # PROTECT: a store with orders can't be deleted by accident.
    store = models.ForeignKey(Store, on_delete=models.PROTECT, related_name="orders")
    subtotal = models.PositiveIntegerField()  # naira, this seller's items
    status = models.CharField(max_length=20, choices=STATUSES, default=AWAITING_PAYMENT)
    # True if, when payment arrived, there wasn't enough stock left for
    # everything (two buyers paid for the last cake at the same moment).
    # The seller sees a warning and should contact the buyer.
    stock_problem = models.BooleanField(default=False)

    dispatched_at = models.DateTimeField(null=True, blank=True)  # when the seller marked it sent
    buyer_reminded_at = models.DateTimeField(null=True, blank=True)  # "report it before..." email

    # ---- Delivery code (proof the buyer got it; see fraud.py) ----
    # Only the BUYER sees it. They give it to the seller/rider at handover,
    # after checking the item. Entering it marks the order delivered and pays
    # the seller; the buyer can't later claim it never arrived.
    delivery_code = models.CharField(max_length=6, blank=True)
    delivery_code_attempts = models.PositiveSmallIntegerField(default=0)  # wrong tries by the seller
    delivered_with_code = models.BooleanField(default=False)

    # ---- Self-dealing (a seller buying from themselves to look trusted) ----
    # Flagged orders still work, but don't count towards the seller's trust,
    # ratings standing or public "sold" count. Staff can see why.
    suspicious = models.BooleanField(default=False)
    suspicious_reason = models.CharField(max_length=200, blank=True)

    # ---- Problems the buyer reports (pauses the seller's payout) ----
    problem_reported_at = models.DateTimeField(null=True, blank=True)
    problem_note = models.TextField(blank=True, max_length=1000)

    # ---- Paying the seller (see payouts.py) ----
    # The buyer's money waits in our Paystack balance until the buyer
    # confirms delivery (or 7 days after sending, if they never answer).
    # Then a Paystack Transfer sends the seller their share.
    NOT_DUE = "not_due"  # buyer hasn't paid yet
    HELD = "held"  # paid; waiting for the buyer to confirm delivery
    PROCESSING = "processing"  # transfer sent to Paystack, not confirmed yet
    PAID_OUT = "paid_out"  # in the seller's bank
    FAILED = "failed"  # the transfer failed; retried automatically / staff look
    NEEDS_ACCOUNT = "needs_account"  # due, but the seller has no payout account
    NO_PAYOUT = "no_payout"  # cancelled: nothing to pay
    PAYOUT_STATUSES = [
        (NOT_DUE, "Not due"),
        (HELD, "Held until delivery"),
        (PROCESSING, "On its way to your bank"),
        (PAID_OUT, "Paid out"),
        (FAILED, "Payout failed (retrying)"),
        (NEEDS_ACCOUNT, "Waiting for your payout account"),
        (NO_PAYOUT, "Nothing to pay (cancelled)"),
    ]
    payout_status = models.CharField(max_length=15, choices=PAYOUT_STATUSES, default=NOT_DUE)
    commission = models.PositiveIntegerField(default=0)  # naira the platform keeps
    seller_amount = models.PositiveIntegerField(default=0)  # naira for the seller (subtotal - commission)
    transfer_reference = models.CharField(max_length=40, blank=True)  # our reference for the Paystack transfer
    payout_note = models.CharField(max_length=300, blank=True)  # why it failed, who paid by hand...
    paid_out_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def buyer(self):
        return self.checkout.buyer

    def __str__(self):
        return f"Order {self.id}: {self.store.name}, ₦{self.subtotal:,} ({self.get_status_display()})"


class PayoutAccount(models.Model):
    """The bank account a seller is paid into (a Paystack transfer recipient).

    The account name comes from the bank (Paystack's "resolve account"),
    never from what the seller types, and must match their verified legal
    name (see payouts.py), so a store's money can't be redirected to
    somebody else's account.
    """

    store = models.OneToOneField(Store, on_delete=models.CASCADE, related_name="payout_account")
    bank_code = models.CharField(max_length=10)
    bank_name = models.CharField(max_length=100)
    account_number = models.CharField(max_length=10)
    account_name = models.CharField(max_length=150)  # as the bank has it
    # False only for registered businesses whose company account name
    # differs from the owner's name; staff can check those in the admin.
    name_matches = models.BooleanField(default=True)
    recipient_code = models.CharField(max_length=40, default="")  # Paystack transfer recipient: "RCP_..."
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def masked_number(self):
        return "******" + self.account_number[-4:]

    def __str__(self):
        return f"{self.store.name}: {self.bank_name} {self.masked_number}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    # PROTECT: a product that was ordered can't be deleted (sellers hide it
    # instead), so the order can still link to it.
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="order_items")
    # Copies from when it was bought:
    name = models.CharField(max_length=150)
    price = models.PositiveIntegerField()  # naira per pack
    pack_size = models.PositiveIntegerField(default=1)
    pack_unit = models.CharField(max_length=40, blank=True)
    quantity = models.PositiveIntegerField()  # packs

    @property
    def line_total(self):
        return self.price * self.quantity

    def __str__(self):
        return f"{self.name} × {self.quantity}"
