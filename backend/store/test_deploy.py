"""Checks for the live-site setup (Vercel): the daily payout job's address,
and that pyproject.toml (Vercel) and requirements.txt (your computer) ask
for the same package versions."""

import re
import tomllib
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIClient

CRON_URL = "/api/cron/release-payouts/"


@override_settings(CRON_SECRET="s3cret-for-tests")
class ReleasePayoutsCronTests(SimpleTestCase):
    def setUp(self):
        self.client = APIClient()

    def test_refuses_calls_without_the_secret(self):
        with mock.patch("orders.views.auto_confirm_and_release") as release:
            self.assertEqual(self.client.get(CRON_URL).status_code, 401)
            wrong = self.client.get(CRON_URL, HTTP_AUTHORIZATION="Bearer guess")
            self.assertEqual(wrong.status_code, 401)
        release.assert_not_called()

    @override_settings(CRON_SECRET="")
    def test_refuses_everything_when_no_secret_is_set(self):
        with mock.patch("orders.views.auto_confirm_and_release") as release:
            reply = self.client.get(CRON_URL, HTTP_AUTHORIZATION="Bearer ")
        self.assertEqual(reply.status_code, 401)
        release.assert_not_called()

    def test_runs_the_payout_job_for_vercel(self):
        with mock.patch("orders.views.auto_confirm_and_release", return_value=(2, 3)) as release:
            reply = self.client.get(CRON_URL, HTTP_AUTHORIZATION="Bearer s3cret-for-tests")
        self.assertEqual(reply.status_code, 200)
        self.assertEqual(reply.json(), {"confirmed": 2, "released": 3})
        release.assert_called_once()


def package_name(requirement):
    """'psycopg[binary]==3.3.9' -> 'psycopg'"""
    return re.split(r"[\[=<>]", requirement, maxsplit=1)[0].strip().lower()


class PackageListsMatchTests(SimpleTestCase):
    def test_pyproject_versions_match_requirements_txt(self):
        backend = Path(settings.BASE_DIR)
        pinned = {}
        for line in (backend / "requirements.txt").read_text(encoding="utf-8").splitlines():
            if "==" in line:
                name, version = line.split("==")
                pinned[name.strip().lower()] = version.strip()

        project = tomllib.loads((backend / "pyproject.toml").read_text(encoding="utf-8"))["project"]
        for requirement in project["dependencies"]:
            name = package_name(requirement)
            version = requirement.split("==")[1]
            with self.subTest(package=name):
                self.assertEqual(pinned.get(name), version, "update requirements.txt or pyproject.toml")
