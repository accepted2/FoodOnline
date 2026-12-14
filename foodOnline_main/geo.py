"""Distance filtering for existing latitude/longitude fields, without GDAL/PostGIS."""
from math import asin, cos, isfinite, radians, sin, sqrt

def coordinates(lat, lon):
    try:
        a, b = float(lat), float(lon)
    except (TypeError, ValueError):
        return None
    if not (isfinite(a) and isfinite(b) and -90 <= a <= 90 and -180 <= b <= 180):
        return None
    return a, b

def search_radius(value):
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if isfinite(result) and 0 < result <= 1000 else None

def distance_km(origin, target):
    lat1, lon1 = map(radians, origin)
    lat2, lon2 = map(radians, target)
    a = sin((lat2-lat1)/2)**2 + cos(lat1)*cos(lat2)*sin((lon2-lon1)/2)**2
    return 6371.0088 * 2 * asin(sqrt(min(1, max(0, a))))

def nearby_vendors(queryset, origin, radius):
    matches = []
    for vendor in queryset.select_related("user_profile", "user"):
        profile = vendor.user_profile
        if profile is None:
            continue
        target = coordinates(profile.latitude, profile.longitude)
        if target is None:
            continue
        distance = distance_km(origin, target)
        if distance <= radius:
            vendor.kms = round(distance, 1)
            matches.append((distance, vendor))
    matches.sort(key=lambda pair: pair[0])
    return [vendor for _, vendor in matches]
