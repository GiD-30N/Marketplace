"""Tests for paying sellers: bank accounts, held payouts released on delivery,
transfers, problems, the daily release job, and the income report.
Run them with:   python manage.py test

Paystack is replaced with fakes (mock.patch): no internet or real money.
"""

import hashlib
import hmac
import json
from datetime import datetime, timedelta
from datetime import timezone as dt_timezone
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from .models import Checkout, Order, PayoutAccount
from .payouts import auto_confirm_and_release, names_match, release_payout
from .tests import SECRET, OrderTestCase

User = get_user_model()
BANKS = [{"name": "Access Bank", "code": "044"}, {"name": "GTBank", "code": "058"}]
TRANSFER_OK = {"status": "success", "transfer_code": "TRF_1"}
TRANSFER_PENDING = {"status": "pending", "transfer_code": "TRF_1"}


class NameMatchTests(TestCase):
    def test_names_match(self):
        yes = [
            ("OKAFOR ADAEZE NKEM", "Adaeze Okafor"),  # any order, extra middle name
            ("ADAEZE OKAFOR", "Adaeze N. Okafor"),
            ("Okafor, Adaeze", "adaeze okafor"),
        ]
        no = [("CHINEDU EZE", "Adaeze Okafor"), ("ADAEZE BELLO", "Adaeze Okafor")]
        for account, legal in yes:
            self.assertTrue(names_match(account, legal), (account, legal))
        for account, legal in no:
            self.assertFalse(names_match(account, legal), (account, legal))


class PayoutAccountTests(OrderTestCase):
    def setUp(self):
        super().setUp()
        self.ada.owner.first_name, self.ada.owner.last_name = "Adaeze", "Okafor"
        self.ada.owner.save()

    def save_account(self, account_name="ADAEZE NKEM OKAFOR", number="0123456789", bank="044"):
        with mock.patch("orders.paystack.list_banks", return_value=BANKS), \
             mock.patch("orders.paystack.resolve_account", return_value=account_name), \
             mock.patch("orders.paystack.create_recipient", return_value="RCP_ada") as rcp, \
             mock.patch("orders.paystack.transfer", return_value=TRANSFER_OK) as transfer:
            res = self.call("put", "/api/my-store/payout-account/",
                            {"bank_code": bank, "account_number": number}, user=self.ada.owner)
        self.recipient, self.transfer = rcp, transfer
        return res

    def test_saving_an_account_in_your_own_name(self):
        res = self.save_account()
        self.assertEqual(res.status_code, 200, res.content)
        body = res.json()
        self.assertEqual(body["account_number"], "******6789")  # never the full number back
        self.assertEqual((body["bank_name"], body["account_name"]), ("Access Bank", "ADAEZE NKEM OKAFOR"))
        account = PayoutAccount.objects.get(store=self.ada)
        self.assertEqual((account.recipient_code, account.account_number), ("RCP_ada", "0123456789"))
        # The bank's name is used for the recipient, not anything the seller typed.
        self.assertEqual(self.recipient.call_args.kwargs["name"], "ADAEZE NKEM OKAFOR")

    def test_someone_elses_account_is_refused(self):
        res = self.save_account(account_name="CHINEDU EZE")
        self.assertEqual(res.status_code, 400)
        self.assertIn("in the name CHINEDU EZE", res.json()["detail"])
        self.assertFalse(PayoutAccount.objects.exists())

    def test_verified_legal_name_from_the_application_is_used(self):
        from sellers.models import SellerApplication

        app = SellerApplication.objects.create(
            user=self.ada.owner, status=SellerApplication.APPROVED, store=self.ada,
            store_name="Ada", description="x" * 20, business_type="individual", area="Yaba, Lagos",
            latitude=6.5, longitude=3.3, street_address="12 Some Street", legal_name="Ngozi Bello",
            phone="08031234567", id_type="nin", id_number="12345678901", id_photo="x.jpg",
            selfie="y.jpg", selfie_challenge="x", terms_version="v", signature="Ngozi Bello",
            agreed_at=timezone.now(),
        )
        self.assertEqual(self.save_account(account_name="ADAEZE OKAFOR").status_code, 400)
        self.assertEqual(self.save_account(account_name="BELLO NGOZI").status_code, 200)
        app.business_type = "registered"
        app.save()
        res = self.save_account(account_name="NGOZI FOODS LIMITED")
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.json()["name_matches"])

    def test_bad_input(self):
        self.assertIn("10 digits", self.save_account(number="123").json()["detail"])
        self.assertIn("Pick your bank", self.save_account(bank="999").json()["detail"])

    def test_adding_an_account_pays_what_was_waiting(self):
        checkout = self.buy([{"product": self.cake.id, "quantity": 1}])
        order = checkout.orders.get()
        Order.objects.filter(pk=order.pk).update(status=Order.DELIVERED, payout_status=Order.NEEDS_ACCOUNT)
        self.save_account()
        order.refresh_from_db()
        self.assertEqual(order.payout_status, Order.PAID_OUT)
        self.assertEqual(self.transfer.call_args.kwargs["amount_naira"], 15000)


class HeldPayoutTests(OrderTestCase):
    """The buyer's money waits until they confirm delivery."""

    def setUp(self):
        super().setUp()
        PayoutAccount.objects.create(store=self.ada, bank_code="044", bank_name="Access Bank",
                                     account_number="0123456789", account_name="ADA", recipient_code="RCP_ada")
        self.checkout = self.buy([{"product": self.cake.id, "quantity": 1}])
        self.order = self.checkout.orders.get()

    def received(self, transfer=TRANSFER_OK):
        with mock.patch("orders.paystack.transfer", return_value=transfer) as fake:
            res = self.call("post", f"/api/orders/{self.order.id}/received/")
        self.order.refresh_from_db()
        return res, fake

    def test_paid_order_is_held_not_paid_out(self):
        self.assertEqual(self.order.payout_status, Order.HELD)
        self.assertEqual(self.order.seller_amount, 15000)

    def test_confirming_delivery_sends_the_seller_their_money(self):
        _, fake = self.received()
        self.assertEqual(self.order.payout_status, Order.PAID_OUT)
        self.assertIsNotNone(self.order.paid_out_at)
        kwargs = fake.call_args.kwargs
        self.assertEqual((kwargs["amount_naira"], kwargs["recipient_code"]), (15000, "RCP_ada"))
        self.assertEqual(kwargs["reference"], f"payout_{self.order.id}")

    @override_settings(PLATFORM_COMMISSION_PERCENT=5)
    def test_commission_is_kept(self):
        checkout = self.buy([{"product": self.pie.id, "quantity": 1}])  # ₦4,000
        order = checkout.orders.get()
        self.assertEqual((order.commission, order.seller_amount), (200, 3800))

    def test_releasing_twice_pays_once(self):
        self.received()
        with mock.patch("orders.paystack.transfer", return_value=TRANSFER_OK) as again:
            release_payout(self.order)
            auto_confirm_and_release()
        again.assert_not_called()

    def test_pending_transfer_is_finished_by_the_webhook(self):
        self.received(transfer=TRANSFER_PENDING)
        self.assertEqual(self.order.payout_status, Order.PROCESSING)
        self.webhook({"event": "transfer.success", "data": {"reference": f"payout_{self.order.id}"}})
        self.order.refresh_from_db()
        self.assertEqual(self.order.payout_status, Order.PAID_OUT)

    def test_failed_transfer_is_retried_by_the_daily_job(self):
        self.received(transfer=TRANSFER_PENDING)
        self.webhook({"event": "transfer.failed", "data": {"reference": f"payout_{self.order.id}",
                                                           "reason": "Account closed"}})
        self.order.refresh_from_db()
        self.assertEqual((self.order.payout_status, self.order.payout_note), (Order.FAILED, "Account closed"))
        with mock.patch("orders.paystack.transfer", return_value=TRANSFER_OK):
            auto_confirm_and_release()
        self.order.refresh_from_db()
        self.assertEqual(self.order.payout_status, Order.PAID_OUT)

    def test_paystack_error_marks_it_failed(self):
        from .paystack import PaystackError
        with mock.patch("orders.paystack.transfer", side_effect=PaystackError("Insufficient balance")):
            self.call("post", f"/api/orders/{self.order.id}/received/")
        self.order.refresh_from_db()
        self.assertEqual((self.order.payout_status, self.order.payout_note), (Order.FAILED, "Insufficient balance"))

    def test_no_payout_account_waits(self):
        PayoutAccount.objects.all().delete()
        self.received()
        self.assertEqual(self.order.payout_status, Order.NEEDS_ACCOUNT)

    def test_cancelled_order_is_never_paid_out(self):
        self.call("patch", f"/api/my-store/orders/{self.order.id}/", {"status": "cancelled"}, user=self.ada.owner)
        self.order.refresh_from_db()
        self.assertEqual(self.order.payout_status, Order.NO_PAYOUT)
        with mock.patch("orders.paystack.transfer") as fake:
            auto_confirm_and_release()
        fake.assert_not_called()

    def webhook(self, event):
        raw = json.dumps(event).encode()
        signature = hmac.new(SECRET.encode(), raw, hashlib.sha512).hexdigest()
        return self.client.post("/api/paystack/webhook/", raw, content_type="application/json",
                                HTTP_X_PAYSTACK_SIGNATURE=signature)


class AutoReleaseAndProblemTests(OrderTestCase):
    def setUp(self):
        super().setUp()
        PayoutAccount.objects.create(store=self.ada, bank_code="044", bank_name="Access Bank",
                                     account_number="0123456789", account_name="ADA", recipient_code="RCP_ada")
        self.order = self.buy([{"product": self.cake.id, "quantity": 1}]).orders.get()
        self.call("patch", f"/api/my-store/orders/{self.order.id}/", {"status": "dispatched"}, user=self.ada.owner)

    def run_job(self, days_later):
        with mock.patch("orders.paystack.transfer", return_value=TRANSFER_OK) as fake:
            auto_confirm_and_release(now=timezone.now() + timedelta(days=days_later))
        self.order.refresh_from_db()
        return fake

    def test_released_7_days_after_sending_if_buyer_is_silent(self):
        self.run_job(days_later=6).assert_not_called()
        self.assertEqual(self.order.payout_status, Order.HELD)
        self.run_job(days_later=8)
        self.assertEqual((self.order.status, self.order.payout_status), (Order.DELIVERED, Order.PAID_OUT))

    def test_problem_pauses_the_payout(self):
        res = self.call("post", f"/api/orders/{self.order.id}/problem/", {"note": "It never arrived"})
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.json()["can_report_problem"])
        self.run_job(days_later=30).assert_not_called()
        self.assertEqual(self.order.payout_status, Order.HELD)
        # The seller can see what the buyer said.
        seller_view = self.call("get", "/api/my-store/orders/", user=self.ada.owner).json()[0]
        self.assertEqual(seller_view["problem_note"], "It never arrived")
        # Even "received" doesn't pay while the problem is open.
        with mock.patch("orders.paystack.transfer") as fake:
            self.call("post", f"/api/orders/{self.order.id}/received/")
        fake.assert_not_called()

    def test_staff_resolve_for_the_seller(self):
        self.call("post", f"/api/orders/{self.order.id}/problem/", {"note": "It never arrived"})
        staff = User.objects.create_superuser("boss", "boss@example.com", "x-strong-pass-1")
        self.client.force_login(staff)
        with mock.patch("orders.paystack.transfer", return_value=TRANSFER_OK):
            self.client.post("/admin/orders/order/", {"action": "release_payout_now",
                                                      "_selected_action": [self.order.id]})
        self.order.refresh_from_db()
        self.assertEqual(self.order.payout_status, Order.PAID_OUT)

    def test_staff_cancel_for_the_buyer(self):
        staff = User.objects.create_superuser("boss", "boss@example.com", "x-strong-pass-1")
        self.client.force_login(staff)
        self.client.post("/admin/orders/order/", {"action": "cancel_and_refund", "_selected_action": [self.order.id]})
        self.order.refresh_from_db()
        self.assertEqual((self.order.status, self.order.payout_status), (Order.CANCELLED, Order.NO_PAYOUT))

    def test_cant_report_after_payout(self):
        with mock.patch("orders.paystack.transfer", return_value=TRANSFER_OK):
            self.call("post", f"/api/orders/{self.order.id}/received/")
        res = self.call("post", f"/api/orders/{self.order.id}/problem/", {"note": "Too late"})
        self.assertEqual(res.status_code, 400)

    def test_the_command_runs(self):
        with mock.patch("orders.paystack.transfer", return_value=TRANSFER_OK):
            call_command("release_payouts", stdout=mock.MagicMock())


class IncomeTests(OrderTestCase):
    def setUp(self):
        super().setUp()
        PayoutAccount.objects.create(store=self.ada, bank_code="044", bank_name="Access Bank",
                                     account_number="0123456789", account_name="ADA", recipient_code="RCP_ada")

    def sale(self, items, paid_at, deliver=False):
        checkout = self.buy(items)
        Checkout.objects.filter(pk=checkout.pk).update(paid_at=paid_at)
        order = checkout.orders.get(store=self.ada)
        if deliver:
            with mock.patch("orders.paystack.transfer", return_value=TRANSFER_OK):
                self.call("post", f"/api/orders/{order.id}/received/")
        return order

    def income(self, month=""):
        return self.call("get", f"/api/my-store/income/?month={month}", user=self.ada.owner).json()

    @override_settings(PLATFORM_COMMISSION_PERCENT=10)
    def test_months_products_and_totals_add_up(self):
        nov = datetime(2026, 11, 10, 12, tzinfo=dt_timezone.utc)
        oct_ = datetime(2026, 10, 5, 12, tzinfo=dt_timezone.utc)
        self.sale([{"product": self.cake.id, "quantity": 1}, {"product": self.pie.id, "quantity": 2}], nov, deliver=True)
        self.sale([{"product": self.pie.id, "quantity": 1}], nov)  # still held
        self.sale([{"product": self.cake.id, "quantity": 1}], oct_, deliver=True)
        cancelled = self.sale([{"product": self.cake.id, "quantity": 1}], nov)
        self.call("patch", f"/api/my-store/orders/{cancelled.id}/", {"status": "cancelled"}, user=self.ada.owner)

        report = self.income()
        s = report["summary"]
        # Cancelled excluded: 3 orders, 5 units, ₦15,000+₦8,000+₦4,000+₦15,000 sales
        self.assertEqual((s["orders"], s["units"], s["sales"]), (3, 5, 42000))
        self.assertEqual((s["fees"], s["earnings"]), (4200, 37800))
        self.assertEqual(s["paid_out"] + s["held"] + s["on_the_way"] + s["waiting_for_account"], s["earnings"])
        self.assertEqual(s["held"], 3600)  # the one not yet received
        # Products add up exactly to the totals
        products = {p["name"]: p for p in report["products"]}
        self.assertEqual(sum(p["units"] for p in products.values()), s["units"])
        self.assertEqual(sum(p["earnings"] for p in products.values()), s["earnings"])
        self.assertEqual(sum(p["sales"] for p in products.values()), s["sales"])
        self.assertEqual((products["Meat Pie"]["units"], products["Meat Pie"]["average_price"]), (3, 4000))
        # Month by month, newest first
        self.assertEqual([m["month"] for m in report["monthly"]], ["2026-11", "2026-10"])
        self.assertEqual(report["monthly"][1]["earnings"], 13500)

        november = self.income("2026-11")
        self.assertEqual(november["summary"]["units"], 4)
        self.assertEqual({p["name"]: p["units"] for p in november["products"]}, {"Meat Pie": 3, "Cake": 1})

    def test_months_follow_lagos_time(self):
        # 23:30 UTC on 30 Nov is 00:30 on 1 Dec in Lagos.
        self.sale([{"product": self.cake.id, "quantity": 1}],
                  datetime(2026, 11, 30, 23, 30, tzinfo=dt_timezone.utc))
        self.assertEqual(self.income()["monthly"][0]["month"], "2026-12")

    def test_bad_month_and_only_own_store(self):
        self.assertIn("month", self.income("November"))
        self.sale([{"product": self.cake.id, "quantity": 1}], timezone.now())
        tobi = self.call("get", "/api/my-store/income/", user=self.tobi.owner).json()
        self.assertEqual(tobi["summary"]["orders"], 0)
