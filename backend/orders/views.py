"""Order endpoints.

Buying (buyer, logged in):
  POST /api/checkout/                     start: cart + delivery -> Paystack link
  POST /api/checkout/<reference>/verify/  back from Paystack: did it work?
  POST /api/paystack/webhook/             Paystack tells us directly (no login; signed)

After paying (buyer):
  GET  /api/orders/                       my orders
  POST /api/orders/<id>/received/         "I've received it"
  POST /api/orders/<id>/rating/           rate the seller (after receiving)

Selling (seller):
  GET   /api/my-store/orders/             orders to pack and send
  PATCH /api/my-store/orders/<id>/        {"status": "dispatched" | "cancelled"}
"""

import hmac
import json
import re

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from store.models import Rating, Store
from store.serializers import RatingSerializer

from . import paystack
from .emails import send_dispatched
from .fraud import CodeProblem, card_disputed, confirm_with_code
from .income import income_report
from .models import Checkout, Order
from .serializers import (
    BuyerOrderSerializer, CheckoutSerializer, SellerOrderSerializer, StartCheckoutSerializer,
)
from .payouts import (
    PayoutAccountProblem, auto_confirm_and_release, check_account, release_payout,
    save_payout_account, transfer_finished,
)
from .services import CheckoutProblem, confirm_payment, start_checkout


def with_details(orders):
    return orders.select_related("store", "checkout", "rating").prefetch_related("items")


class StartCheckout(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "checkout"

    def post(self, request):
        if not paystack.configured():
            return Response(
                {"detail": "Payments aren't set up on this server yet."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        data = StartCheckoutSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        delivery = {k: v for k, v in data.validated_data.items() if k.startswith("delivery_")}
        try:
            checkout = start_checkout(request.user, data.validated_data["items"], delivery)
        except CheckoutProblem as problem:
            return Response({"detail": str(problem)}, status=status.HTTP_400_BAD_REQUEST)

        try:
            payment_url = paystack.initialize(
                email=request.user.email,
                amount_naira=checkout.total,
                reference=checkout.reference,
                callback_url=f"{settings.FRONTEND_URL}/checkout/complete",
                metadata={"checkout_id": checkout.id, "orders": checkout.orders.count()},
            )
        except paystack.PaystackError as error:
            checkout.status = Checkout.FAILED
            checkout.save(update_fields=["status"])
            return Response(
                {"detail": f"Couldn't start the payment: {error} Please try again."},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        return Response(
            {"reference": checkout.reference, "payment_url": payment_url, "total": checkout.total},
            status=status.HTTP_201_CREATED,
        )


class VerifyCheckout(APIView):
    """The buyer is back from Paystack. Ask Paystack what happened."""

    permission_classes = [IsAuthenticated]

    def post(self, request, reference):
        checkout = get_object_or_404(Checkout, reference=reference, buyer=request.user)
        if checkout.status != Checkout.PAID:
            try:
                checkout = confirm_payment(checkout, paystack.verify(reference))
            except paystack.PaystackError as error:
                return Response(
                    {"detail": f"Couldn't check the payment with Paystack: {error}"},
                    status=status.HTTP_502_BAD_GATEWAY,
                )
        checkout = Checkout.objects.prefetch_related(
            "orders__items", "orders__store", "orders__rating"
        ).get(pk=checkout.pk)
        return Response(CheckoutSerializer(checkout).data)


class PaystackWebhook(APIView):
    """Paystack calls this when a payment succeeds, even if the buyer
    closed the page before coming back. No login: the signature proves
    it's from Paystack. Always answer 200 once the signature is good,
    or Paystack keeps retrying."""

    authentication_classes = []
    permission_classes = []

    def post(self, request):
        raw = request.body  # the exact bytes Paystack signed
        if not paystack.valid_webhook_signature(raw, request.headers.get("x-paystack-signature")):
            return Response(status=status.HTTP_401_UNAUTHORIZED)
        try:
            event = json.loads(raw)
        except ValueError:
            return Response(status=status.HTTP_400_BAD_REQUEST)

        kind = event.get("event")
        data = event.get("data") or {}
        if kind == "charge.success":
            checkout = Checkout.objects.filter(reference=data.get("reference")).first()
            if checkout:
                confirm_payment(checkout, data)
        elif kind == "charge.dispute.create":  # buyer disputed the card payment (chargeback)
            charge = data.get("transaction") or {}
            card_disputed(charge.get("reference") or data.get("reference"))
        elif kind == "transfer.success":  # a seller's payout reached their bank
            transfer_finished(data.get("reference"), succeeded=True)
        elif kind in ("transfer.failed", "transfer.reversed"):
            transfer_finished(data.get("reference"), succeeded=False, reason=data.get("reason", ""))
        return Response(status=status.HTTP_200_OK)


# ---- Buyer: my orders ----

class BuyerOrders(generics.ListAPIView):
    """Paid orders only. Unpaid checkouts just mean someone left the payment page."""

    permission_classes = [IsAuthenticated]
    serializer_class = BuyerOrderSerializer

    def get_queryset(self):
        return with_details(
            Order.objects.filter(checkout__buyer=self.request.user).exclude(
                status=Order.AWAITING_PAYMENT
            )
        )


def buyer_order(request, pk):
    return get_object_or_404(
        with_details(Order.objects.filter(checkout__buyer=request.user)), pk=pk
    )


class OrderReceived(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        order = buyer_order(request, pk)
        if order.status not in (Order.PAID, Order.DISPATCHED):
            return Response(
                {"detail": f"This order is {order.get_status_display().lower()}."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        order.status = Order.DELIVERED
        order.save(update_fields=["status", "updated_at"])
        release_payout(order)  # the seller's money is no longer held
        return Response(BuyerOrderSerializer(order).data)


class ReportProblem(APIView):
    """POST /api/orders/<id>/problem/  {"note": "It never arrived"}
    Pauses the seller's payout (and the 7-day automatic release) until our
    team has looked at it in the admin panel."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        order = buyer_order(request, pk)
        note = str(request.data.get("note", "")).strip()
        if len(note) < 5:
            return Response({"note": ["Tell us what went wrong."]}, status=status.HTTP_400_BAD_REQUEST)
        # Only before delivery is confirmed (by the buyer, or by the seller entering the
        # buyer's delivery code). After that it's a support conversation, with evidence:
        # otherwise a buyer could take the item and then claim it never came.
        if order.status not in (Order.PAID, Order.DISPATCHED) or order.payout_status not in (
            Order.HELD, Order.NEEDS_ACCOUNT, Order.FAILED,
        ):
            return Response(
                {"detail": "This order has been confirmed as delivered, so it can't be reported here. "
                           "Contact us with photos and we'll look into it."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        order.problem_reported_at = timezone.now()
        order.problem_note = note[:1000]
        order.save(update_fields=["problem_reported_at", "problem_note", "updated_at"])
        return Response(BuyerOrderSerializer(order).data)


class OrderRating(APIView):
    """Rate the seller of an order you've received. Once per order."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        with transaction.atomic():
            order = buyer_order(request, pk)
            if order.status != Order.DELIVERED:
                return Response(
                    {"detail": "You can rate the seller once you've received your order."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if Rating.objects.filter(order=order).exists():
                return Response(
                    {"detail": "You've already rated this order."}, status=status.HTTP_400_BAD_REQUEST
                )
            rating = RatingSerializer(data=request.data)
            rating.is_valid(raise_exception=True)
            rating.save(store=order.store, order=order)
        return Response(rating.data, status=status.HTTP_201_CREATED)


# ---- Seller: orders to fulfil ----

def seller_orders(request):
    store = get_object_or_404(Store, owner=request.user)
    return with_details(store.orders.exclude(status=Order.AWAITING_PAYMENT))


class SellerOrders(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = SellerOrderSerializer

    def get_queryset(self):
        return seller_orders(self.request)


# What a seller may change an order to, from each status.
SELLER_MOVES = {
    Order.PAID: {Order.DISPATCHED, Order.CANCELLED},
    Order.DISPATCHED: {Order.CANCELLED},
}


class SellerOrderUpdate(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        order = get_object_or_404(seller_orders(request), pk=pk)
        new = request.data.get("status")
        if new not in SELLER_MOVES.get(order.status, set()):
            return Response(
                {"detail": f"An order that's {order.get_status_display().lower()} can't be changed to that."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        order.status = new
        if new == Order.DISPATCHED:
            order.dispatched_at = timezone.now()  # starts the 7-day automatic release
        if new == Order.CANCELLED:
            order.payout_status = Order.NO_PAYOUT  # the money is still ours to refund
        order.save(update_fields=["status", "dispatched_at", "payout_status", "updated_at"])
        if new == Order.DISPATCHED:
            send_dispatched(order)  # tells the buyer: check it, then give the code, or report it
        return Response(SellerOrderSerializer(order).data)


class SellerConfirmDelivery(APIView):
    """POST /api/my-store/orders/<id>/confirm-delivery/  {"code": "482913"}
    The seller enters the delivery code the buyer gave them at handover.
    The order is then delivered and the seller is paid straight away."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "phone"  # same kind of limit as guessing phone codes

    def post(self, request, pk):
        order = get_object_or_404(seller_orders(request), pk=pk)
        try:
            order = confirm_with_code(order, str(request.data.get("code", "")))
        except CodeProblem as problem:
            return Response({"code": [str(problem)]}, status=status.HTTP_400_BAD_REQUEST)
        order = with_details(Order.objects.filter(pk=order.pk)).get()
        return Response(SellerOrderSerializer(order).data)


# ---- Seller: where their money goes ----

# Sandbox stores (store/demo.py) never earn, so they can't add a bank account.
def demo_payouts_off():
    return Response(
        {"detail": "Payouts are switched off in the demo store. Real sellers add their bank account here."},
        status=status.HTTP_403_FORBIDDEN,
    )

class Banks(APIView):
    """GET /api/banks/  -> [{"name", "code"}, ...] Nigerian banks, from Paystack."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not paystack.configured():
            return Response({"detail": "Payments aren't set up on this server yet."},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        try:
            return Response(paystack.list_banks())
        except paystack.PaystackError as error:
            return Response({"detail": str(error)}, status=status.HTTP_502_BAD_GATEWAY)


class MyPayoutAccount(APIView):
    """GET /api/my-store/payout-account/  -> the seller's account (masked), or 404
    PUT /api/my-store/payout-account/  {"bank_code", "account_number"} -> save it
    POST /api/my-store/payout-account/check/ (see CheckPayoutAccount) -> preview the name
    """

    permission_classes = [IsAuthenticated]
    throttle_scope = "payout"

    def get_throttles(self):
        return super().get_throttles() if self.request.method != "GET" else []

    def get(self, request):
        store = get_object_or_404(Store, owner=request.user)
        account = getattr(store, "payout_account", None)
        if account is None:
            return Response({"detail": "No payout account yet."}, status=status.HTTP_404_NOT_FOUND)
        return Response(payout_account_json(account))

    def put(self, request):
        store = get_object_or_404(Store, owner=request.user)
        if store.is_demo:
            return demo_payouts_off()
        if not paystack.configured():
            return Response({"detail": "Payments aren't set up on this server yet."},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        try:
            account = save_payout_account(
                store, str(request.data.get("bank_code", "")), str(request.data.get("account_number", "")).strip()
            )
        except PayoutAccountProblem as problem:
            return Response({"detail": str(problem)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(payout_account_json(account))


class CheckPayoutAccount(APIView):
    """POST /api/my-store/payout-account/check/ {"bank_code", "account_number"}
    -> {"account_name", "name_matches"}: shows the seller whose account it is
    before they save. Saving checks again (never trusts this answer)."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "payout"

    def post(self, request):
        store = get_object_or_404(Store, owner=request.user)
        if store.is_demo:
            return demo_payouts_off()
        if not paystack.configured():
            return Response({"detail": "Payments aren't set up on this server yet."},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        try:
            name, matches = check_account(
                store, str(request.data.get("bank_code", "")), str(request.data.get("account_number", "")).strip()
            )
        except PayoutAccountProblem as problem:
            return Response({"detail": str(problem)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"account_name": name, "name_matches": matches})


def payout_account_json(account):
    return {
        "bank_name": account.bank_name,
        "bank_code": account.bank_code,
        "account_number": account.masked_number,  # never the full number back
        "account_name": account.account_name,
        "name_matches": account.name_matches,
        "updated_at": account.updated_at,
    }


class MyIncome(APIView):
    """GET /api/my-store/income/?month=2026-11  (month optional)
    -> {"month", "summary": {orders, units, sales, fees, earnings, paid_out,
        on_the_way, held, waiting_for_account}, "monthly": [...], "products": [...]}
    "monthly" always covers every month; "summary" and "products" follow ?month."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        store = get_object_or_404(Store, owner=request.user)
        month = request.query_params.get("month") or None
        if month and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
            return Response({"month": ["Use the form 2026-11."]}, status=status.HTTP_400_BAD_REQUEST)
        return Response(income_report(store, month))


class ReleasePayoutsCron(APIView):
    """GET /api/cron/release-payouts/  -> {"confirmed": 2, "released": 3}

    The same as `python manage.py release_payouts`, for the live site:
    Vercel calls it once a day (backend/vercel.json) and sends
    "Authorization: Bearer <CRON_SECRET>". Anyone else gets 401.
    Safe to call twice: nobody is ever paid twice.
    """

    authentication_classes = []  # not a user login; checked below

    def get(self, request):
        expected = f"Bearer {settings.CRON_SECRET}"
        given = request.headers.get("Authorization", "")
        if not settings.CRON_SECRET or not hmac.compare_digest(given, expected):
            return Response({"detail": "Not allowed."}, status=status.HTTP_401_UNAUTHORIZED)
        confirmed, released = auto_confirm_and_release()
        return Response({"confirmed": confirmed, "released": released})
