from django.contrib import admin, messages
from django.utils import timezone

from .models import Checkout, Order, OrderItem, PayoutAccount
from .fraud import buyer_history
from .payouts import release_payout


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ["product", "name", "price", "pack_size", "pack_unit", "quantity"]
    can_delete = False


class OrderInline(admin.TabularInline):
    model = Order
    extra = 0
    readonly_fields = ["store", "subtotal", "status", "stock_problem"]
    can_delete = False
    show_change_link = True


@admin.register(Checkout)
class CheckoutAdmin(admin.ModelAdmin):
    list_display = ["reference", "buyer", "total", "status", "paid_at", "created_at"]
    list_filter = ["status"]
    search_fields = ["reference", "buyer__email", "delivery_phone"]
    # Money records: look, don't edit. Payments are confirmed by Paystack only.
    readonly_fields = ["buyer", "reference", "total", "status", "paid_at"]
    inlines = [OrderInline]


class ProblemFilter(admin.SimpleListFilter):
    title = "problem reported"
    parameter_name = "problem"

    def lookups(self, request, model_admin):
        return [("open", "Buyer reported a problem")]

    def queryset(self, request, queryset):
        if self.value() == "open":
            return queryset.filter(problem_reported_at__isnull=False).exclude(
                payout_status__in=[Order.PAID_OUT, Order.NO_PAYOUT]
            )
        return queryset


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    """Orders, and the money held for sellers.

    Buyer reported a problem? Filter by "problem reported", read the note,
    talk to both sides, then either:
      - "Seller delivered: release the payout"  (buyer was wrong / it's sorted), or
      - "Cancel: buyer gets a refund"  (then refund in the Paystack dashboard).
    Payouts stuck on "Waiting for payout account" or "failed" retry by
    themselves (python manage.py release_payouts); you can also pay by hand.

    Before deciding a problem, check "Evidence": was the delivery code used
    (then the buyer had it in hand), did the bank report a card dispute, and
    how often has this buyer reported problems before?
    """

    list_display = [
        "id", "store", "subtotal", "seller_amount", "status", "payout_status",
        "problem_reported_at", "delivered_with_code", "suspicious", "paid_out_at", "created_at",
    ]
    list_filter = [ProblemFilter, "suspicious", "delivered_with_code", "payout_status", "status",
                   "stock_problem", "store"]
    search_fields = ["checkout__reference", "checkout__buyer__email", "transfer_reference"]
    readonly_fields = [
        "checkout", "store", "subtotal", "commission", "seller_amount", "status", "payout_status",
        "transfer_reference", "payout_note", "dispatched_at", "problem_reported_at", "problem_note",
        "paid_out_at", "evidence", "delivered_with_code", "delivery_code_attempts", "suspicious",
        "suspicious_reason", "buyer_reminded_at",
    ]

    @admin.display(description="Evidence")
    def evidence(self, order):
        history = buyer_history(order.checkout.buyer)
        lines = [
            "Delivery code: " + ("USED by the seller at handover (the buyer had the item)."
                                 if order.delivered_with_code else "not used."),
            f"Sent: {order.dispatched_at:%d %b %Y %H:%M}." if order.dispatched_at else "Not marked as sent.",
            "Card dispute (chargeback) opened by the buyer's bank."
            if order.checkout.card_dispute_at else "No card dispute.",
            f"This buyer: {history['problems']} problem report(s) in {history['orders']} paid order(s)"
            + (f", {history['card_disputes']} card dispute(s)." if history["card_disputes"] else "."),
        ]
        if order.suspicious:
            lines.append(f"Possible self-dealing: {order.suspicious_reason}")
        return " ".join(lines)
    inlines = [OrderItemInline]
    actions = ["release_payout_now", "cancel_and_refund", "mark_paid_by_hand"]

    @admin.action(description="Seller delivered: release the payout")
    def release_payout_now(self, request, queryset):
        done = 0
        for order in queryset.exclude(payout_status__in=[Order.PAID_OUT, Order.PROCESSING, Order.NO_PAYOUT]):
            if order.status not in (Order.PAID, Order.DISPATCHED, Order.DELIVERED):
                continue
            order.status = Order.DELIVERED
            order.problem_reported_at = None  # resolved in the seller's favour
            order.save(update_fields=["status", "problem_reported_at", "updated_at"])
            order = release_payout(order)
            done += 1
            if order.payout_status in (Order.FAILED, Order.NEEDS_ACCOUNT):
                self.message_user(request, f"Order {order.pk}: {order.get_payout_status_display()}. "
                                  f"{order.payout_note}", messages.WARNING)
        self.message_user(request, f"Released {done} payout(s).", messages.SUCCESS)

    @admin.action(description="Cancel: buyer gets a refund (refund them in Paystack after)")
    def cancel_and_refund(self, request, queryset):
        count = queryset.exclude(payout_status__in=[Order.PAID_OUT, Order.PROCESSING]).exclude(
            status=Order.AWAITING_PAYMENT
        ).update(status=Order.CANCELLED, payout_status=Order.NO_PAYOUT, updated_at=timezone.now())
        self.message_user(
            request,
            f"Cancelled {count} order(s). Now refund the buyer in the Paystack dashboard "
            "(Transactions -> the payment -> Refund). Orders already paid out were skipped.",
            messages.WARNING,
        )

    @admin.action(description="Mark as paid by hand (I sent the seller the money myself)")
    def mark_paid_by_hand(self, request, queryset):
        count = queryset.filter(payout_status__in=[Order.NEEDS_ACCOUNT, Order.FAILED]).update(
            payout_status=Order.PAID_OUT, paid_out_at=timezone.now(),
            payout_note=f"Paid by hand by {request.user}",
        )
        self.message_user(request, f"Marked {count} order(s) as paid by hand.", messages.SUCCESS)


@admin.register(PayoutAccount)
class PayoutAccountAdmin(admin.ModelAdmin):
    list_display = ["store", "bank_name", "masked", "account_name", "name_matches", "updated_at"]
    list_filter = ["name_matches", "bank_name"]
    search_fields = ["store__name", "account_name"]
    # Changed only by the seller, through the bank check (never typed in here)
    readonly_fields = [
        "store", "bank_code", "bank_name", "account_number", "account_name", "name_matches",
        "recipient_code",
    ]

    @admin.display(description="Account")
    def masked(self, obj):
        return obj.masked_number

    def has_add_permission(self, request):
        return False
