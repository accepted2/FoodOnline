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
    return render(request, "home.html", {"vendors": vendors})

def health(request):
    from django.http import JsonResponse
    from django.db import connection
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})
