#!/usr/bin/env bash
set -euo pipefail
python -m pip install -r requirements.txt
# This legacy repository has incomplete tracked migrations. Generate missing
# initial migrations in the build output; review before using an old database.
python manage.py makemigrations accounts vendor menu marketplace customers orders --noinput
python manage.py check
python manage.py collectstatic --noinput

python -m unittest foodOnline_main.test_geo
if [[ "${FOODONLINE_SQLITE_DEMO:-}" == "1" ]]; then
    python manage.py migrate --noinput
    python manage.py shell -c "from foodOnline_main.demo import seed_demo; seed_demo()"
    python manage.py shell -c "from vendor.models import Vendor; from foodOnline_main.geo import nearby_vendors; qs=Vendor.objects.filter(is_approved=True,user__is_active=True); assert len(nearby_vendors(qs,(50.4501,30.5234),5))==1; assert len(nearby_vendors(qs,(50.4501,30.5234),25))==3; print('DEMO_GEO_OK')"
fi
if [[ "${FOODONLINE_SQLITE_DEMO:-}" == "1" ]]; then
    python manage.py shell -c "from foodOnline_main.demo import verify_demo; verify_demo()"
fi
