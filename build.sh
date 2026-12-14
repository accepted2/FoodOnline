#!/usr/bin/env bash
set -euo pipefail
python -m pip install -r requirements.txt
# This legacy repository has incomplete tracked migrations. Generate missing
# initial migrations in the build output; review before using an old database.
python manage.py makemigrations accounts vendor menu marketplace customers orders --noinput
python manage.py check
python manage.py collectstatic --noinput
