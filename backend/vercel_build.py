"""Vercel runs this on every deploy (pyproject.toml, [tool.vercel.scripts]).

1. Brings the database up to date (migrate).
2. Adds the sample sellers and products, so the live demo isn't empty.
   Safe every time: it only adds what's missing. SEED_DEMO_DATA=false stops it.
3. Creates your admin login from DJANGO_SUPERUSER_USERNAME / _EMAIL /
   _PASSWORD (Vercel has no console to run createsuperuser in). After the
   first deploy it already exists, which is fine.

Locally you don't need this: use `python manage.py migrate` as usual.
"""

import os

import django
from django.core.management import CommandError, call_command

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

print("Updating the database...")
call_command("migrate", interactive=False)

if os.environ.get("SEED_DEMO_DATA", "true").lower() == "true":
    print("Adding sample data...")
    call_command("seed")

if os.environ.get("DJANGO_SUPERUSER_PASSWORD"):
    try:
        call_command("createsuperuser", interactive=False)
        print("Admin user created.")
    except CommandError as error:
        print(f"Admin user not created ({error}). Usually it already exists.")
