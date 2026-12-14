from django.shortcuts import render
from vendor.models import Vendor
from .geo import coordinates, nearby_vendors

def get_or_set_current_location(request):
    if "lat" in request.GET or "lng" in request.GET:
        location = coordinates(request.GET.get("lat"), request.GET.get("lng"))
        if location is not None:
            request.session["lat"], request.session["lng"] = location
        else:
            request.session.pop("lat", None)
            request.session.pop("lng", None)
        return location
    return coordinates(request.session.get("lat"), request.session.get("lng"))

def home(request):
    location = get_or_set_current_location(request)
    vendors = Vendor.objects.filter(is_approved=True, user__is_active=True)
    if location is not None:
        vendors = nearby_vendors(vendors, location, 1000)
    else:
        vendors = vendors[:8]
    from django.conf import settings
    from .demo import LOCATIONS
    return render(request, "home.html", {"vendors": vendors, "demo_locations": LOCATIONS if settings.FOODONLINE_SQLITE_DEMO else (), "cuisines": [{"name": n, "icon": i} for n,i in (("Pizza","🍕"),("Burger","🍔"),("Chicken","🍗"),("Rice","🍚"),("Seafood","🍤"))]})

def health(request):
    from django.http import JsonResponse
    from django.db import connection
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        # A reachable database without the application schema is not healthy.
        Vendor.objects.exists()
    except Exception:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})

def demo_image(request, filename):
    from django.conf import settings
    from django.http import FileResponse, Http404
    from .demo import ASSETS
    if not settings.FOODONLINE_SQLITE_DEMO or filename not in ASSETS:
        raise Http404
    path = settings.BASE_DIR / ASSETS[filename]
    if not path.is_file():
        raise Http404
    return FileResponse(path.open("rb"), content_type="image/jpeg")
