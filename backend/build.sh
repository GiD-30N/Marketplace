#!/usr/bin/env bash
# Render runs this on every deploy (see render.yaml). Locally you don't need it.
set -o errexit  # stop at the first failing step

pip install -r requirements.txt

# Gather the admin panel's CSS/JS into staticfiles/ for WhiteNoise to serve.
python manage.py collectstatic --no-input

# Bring the Postgres database up to date.
python manage.py migrate --no-input

# Sample sellers and products, so the live demo isn't empty. Safe to run
# every time: it only adds what's missing. Set SEED_DEMO_DATA=false to stop.
if [ "${SEED_DEMO_DATA:-true}" = "true" ]; then
  python manage.py seed
fi

# Your admin login, from DJANGO_SUPERUSER_USERNAME / _EMAIL / _PASSWORD in
# Render's Environment tab (Render's free plan has no console to run
# createsuperuser in). After the first deploy it already exists; that's fine.
if [ -n "${DJANGO_SUPERUSER_PASSWORD:-}" ]; then
  python manage.py createsuperuser --no-input || echo "Admin user already exists, skipping."
fi
