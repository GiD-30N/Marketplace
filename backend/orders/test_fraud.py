"""Tests for the anti-fraud rules (orders/fraud.py), written as the tricks
people might try. Run them with:   python manage.py test
"""

import hashlib
import hmac
import json
from datetime import timedelta
from unittest import mock

from django.core import mail
from django.utils import timezone

from accounts.models import PhoneVerification
from store import trust

from .models import Order, PayoutAccount
from .payouts import auto_confirm_and_release
from .tests import SECRET, OrderTestCase

TRANSFER_OK = {"status": "success", "transfer_code": "TRF_1"}


class FraudTestCase(OrderTestCase):
    def setUp(self):
        super().setUp()
        PayoutAccount.objects.create(store=self.ada, bank_code="044", bank_name="Access Bank",
                                     account_number="0123456789", account_name="ADA", recipient_code="RCP_ada")
        self.order = self.buy([{"product": self.cake.id, "quantity": 1}]).orders.get()

    def seller(self, method, path, data=None):
        return self.call(method, path, data, user=self.ada.owner)

    def send(self):
        return self.seller("patch", f"/api/my-store/orders/{self.order.id}/", {"status": "dispatched"})

    def enter_code(self, code):
        with mock.patch("orders.paystack.transfer", return_value=TRANSFER_OK):
            res = self.seller("post", f"/api/my-store/orders/{self.order.id}/confirm-delivery/", {"code": code})
        self.order.refresh_from_db()
        return res

    def buyer_order(self):
        return self.call("get", "/api/orders/").json()[0]


class DeliveryCodeTests(FraudTestCase):
    def test_buyer_sees_their_code_but_the_seller_never_does(self):
        code = self.buyer_order()["delivery_code"]
        self.assertRegex(code, r"^\d{6}$")
        seller_body = self.seller("get", "/api/my-store/orders/").content.decode()
        self.assertNotIn(code, seller_body)
        self.assertNotIn("delivery_code\"", seller_body)

    def test_code_at_handover_pays_the_seller_and_locks_out_false_claims(self):
        """The "smart buyer": gets the item, then says it never came."""
        self.send()
        res = self.enter_code(self.order.delivery_code)
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual((self.order.status, self.order.payout_status), (Order.DELIVERED, Order.PAID_OUT))
        self.assertTrue(self.order.delivered_with_code)
        # Now the buyer tries to claim it never arrived:
        res = self.call("post", f"/api/orders/{self.order.id}/problem/", {"note": "It never arrived"})
        self.assertEqual(res.status_code, 400)
        self.assertIn("confirmed as delivered", res.json()["detail"])
        self.assertIsNone(self.buyer_order()["delivery_code"])  # no longer shown

    def test_wrong_codes_lock_after_five(self):
        self.send()
        real = self.order.delivery_code
        wrong = "000000" if real != "000000" else "111111"
        for _ in range(5):
            self.assertEqual(self.enter_code(wrong).status_code, 400)
        res = self.enter_code(real)  # even the right code is refused now
        self.assertIn("Too many wrong codes", res.json()["code"][0])
        self.assertEqual(self.order.payout_status, Order.HELD)

    def test_seller_cant_use_a_code_on_another_sellers_order(self):
        res = self.call("post", f"/api/my-store/orders/{self.order.id}/confirm-delivery/",
                        {"code": self.order.delivery_code}, user=self.tobi.owner)
        self.assertEqual(res.status_code, 404)

    def test_code_refused_once_a_problem_is_reported(self):
        self.send()
        self.call("post", f"/api/orders/{self.order.id}/problem/", {"note": "Box was empty"})
        res = self.enter_code(self.order.delivery_code)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.order.payout_status, Order.HELD)


class ConfirmThenComplainTests(FraudTestCase):
    def test_no_reports_after_the_buyer_confirmed_receipt(self):
        """Taps "I've received it", then wants their money back."""
        PayoutAccount.objects.all().delete()  # so the payout is still "pending" afterwards
        self.call("post", f"/api/orders/{self.order.id}/received/")
        self.order.refresh_from_db()
        self.assertEqual(self.order.payout_status, Order.NEEDS_ACCOUNT)
        self.assertFalse(self.buyer_order()["can_report_problem"])
        res = self.call("post", f"/api/orders/{self.order.id}/problem/", {"note": "Changed my mind"})
        self.assertEqual(res.status_code, 400)

    def test_buyers_cant_cancel(self):
        res = self.call("patch", f"/api/my-store/orders/{self.order.id}/", {"status": "cancelled"})
        self.assertEqual(res.status_code, 404)  # the buyer has no store: only sellers cancel


class ChargebackTests(FraudTestCase):
    def webhook(self, event):
        raw = json.dumps(event).encode()
        signature = hmac.new(SECRET.encode(), raw, hashlib.sha512).hexdigest()
        return self.client.post("/api/paystack/webhook/", raw, content_type="application/json",
                                HTTP_X_PAYSTACK_SIGNATURE=signature)

    def test_card_dispute_freezes_unpaid_payouts(self):
        """Receives the item, then asks the bank to reverse the card payment."""
        self.webhook({"event": "charge.dispute.create",
                      "data": {"transaction": {"reference": self.order.checkout.reference}}})
        self.order.refresh_from_db()
        self.assertIsNotNone(self.order.checkout.card_dispute_at)
        self.assertIn("chargeback", self.order.problem_note)
        with mock.patch("orders.paystack.transfer") as fake:
            self.call("post", f"/api/orders/{self.order.id}/received/")
            auto_confirm_and_release(now=timezone.now() + timedelta(days=30))
        fake.assert_not_called()

    def test_dispute_after_payout_is_recorded_for_staff(self):
        self.send()
        self.enter_code(self.order.delivery_code)  # paid out with proof of delivery
        self.webhook({"event": "charge.dispute.create",
                      "data": {"transaction": {"reference": self.order.checkout.reference}}})
        self.order.refresh_from_db()
        self.assertIsNotNone(self.order.checkout.card_dispute_at)  # evidence: code was used
        self.assertEqual(self.order.payout_status, Order.PAID_OUT)


class SilentSellerTests(FraudTestCase):
    def test_buyer_is_told_when_its_sent_and_reminded_before_the_deadline(self):
        """Seller marks "sent" but never ships, hoping the 7-day release pays them."""
        mail.outbox.clear()
        self.send()
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(self.order.delivery_code, mail.outbox[0].body)
        self.assertIn("report a problem", mail.outbox[0].body)
        with mock.patch("orders.paystack.transfer", return_value=TRANSFER_OK) as fake:
            auto_confirm_and_release(now=timezone.now() + timedelta(days=5, hours=1))
            auto_confirm_and_release(now=timezone.now() + timedelta(days=5, hours=2))
        fake.assert_not_called()  # not paid yet
        self.assertEqual(len(mail.outbox), 2)  # one reminder, not one per run
        self.assertIn("Has your order", mail.outbox[1].subject)


class SelfDealingTests(OrderTestCase):
    def test_seller_buying_from_themselves_doesnt_earn_trust(self):
        """A seller uses a second account to buy from themselves and look trusted."""
        PhoneVerification.objects.create(user=self.ada.owner, phone="08031234567", code_hash="x",
                                         verified_at=timezone.now())
        order = self.buy([{"product": self.cake.id, "quantity": 1}]).orders.get()  # delivery phone 0803 123 4567
        self.assertTrue(order.suspicious)
        self.assertIn("08031234567", order.suspicious_reason)
        Order.objects.filter(pk=order.pk).update(status=Order.DELIVERED)
        s = trust.standing(self.ada)
        self.assertEqual(s.delivered_orders, 0)  # doesn't count
        stores = {x["slug"]: x["sold_count"] for x in self.client.get("/api/stores/").json()}
        self.assertEqual(stores["ada"], 0)  # nor in the public sold count

    def test_normal_buyers_arent_flagged(self):
        order = self.buy([{"product": self.cake.id, "quantity": 1}]).orders.get()
        self.assertFalse(order.suspicious)


class PayoutAccountAlertTests(OrderTestCase):
    def test_seller_is_emailed_when_the_bank_changes(self):
        """A hijacked login changes where the money goes."""
        self.ada.owner.first_name, self.ada.owner.last_name = "Adaeze", "Okafor"
        self.ada.owner.save()
        mail.outbox.clear()
        with mock.patch("orders.paystack.list_banks", return_value=[{"name": "Access Bank", "code": "044"}]), \
             mock.patch("orders.paystack.resolve_account", return_value="ADAEZE OKAFOR"), \
             mock.patch("orders.paystack.create_recipient", return_value="RCP_x"):
            self.call("put", "/api/my-store/payout-account/",
                      {"bank_code": "044", "account_number": "0123456789"}, user=self.ada.owner)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["ada@example.com"])
        self.assertIn("WASN'T you", mail.outbox[0].body)
        self.assertIn("******6789", mail.outbox[0].body)
