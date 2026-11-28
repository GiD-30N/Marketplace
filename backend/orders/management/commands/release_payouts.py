"""python manage.py release_payouts

Run once a day (Windows Task Scheduler locally; cron or your host's
scheduler on the live server). It:
  1. treats orders sent PAYOUT_AUTO_CONFIRM_DAYS ago, whose buyer never
     confirmed or reported a problem, as received, and
  2. pays every seller whose money is due (including retrying failed
     transfers and sellers who've just added a payout account).
Safe to run as often as you like: nobody is ever paid twice.
"""

from django.core.management.base import BaseCommand

from orders.payouts import auto_confirm_and_release


class Command(BaseCommand):
    help = "Auto-confirm old sent orders and release sellers' held payouts."

    def handle(self, *args, **options):
        confirmed, released = auto_confirm_and_release()
        self.stdout.write(f"Auto-confirmed {confirmed} order(s); released {released} payout(s).")
