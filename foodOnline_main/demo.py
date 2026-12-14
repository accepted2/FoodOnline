"""Synthetic catalogue for the isolated SQLite demo. No historical user data."""
from django.conf import settings
from django.db import transaction
from accounts.models import User, UserProfile
from vendor.models import Vendor, OpeningHour
from menu.models import Category, FoodItem

# Only public, already bundled food photographs; no personal images or licenses.
ASSETS = {
    "pizza.jpg": "media/foodimages/pizza-600x600.jpg",
    "burger.jpg": "media/foodimages/burger-600x600.jpg",
    "chicken.jpg": "media/foodimages/chicken-600x600.jpg",
    "rice.jpg": "media/foodimages/rice-bowl.jpg",
    "seafood.jpg": "media/foodimages/seafood-600x600.jpg",
    "cover.jpg": "static/extra-images/cover-photo01.jpg",
}
LOCATIONS = (
    ("Kyiv", 50.4501, 30.5234),
    ("Kyiv Obolon", 50.5060, 30.4980),
    ("Brovary", 50.5111, 30.7909),
    ("Kharkiv", 49.9935, 36.2304),
)
RESTAURANTS = (
    ("demo-pizza", "Demo Pizza Kitchen", "Kyiv", 50.4501, 30.5234, "Pizza", "pizza.jpg",
     (("Margherita", "8.90", "pizza.jpg"), ("Chicken pizza", "11.50", "pizza.jpg"))),
    ("demo-burger", "Demo Burger House", "Kyiv Obolon", 50.5060, 30.4980, "Burgers", "burger.jpg",
     (("Classic burger", "7.50", "burger.jpg"), ("Grilled chicken", "9.50", "chicken.jpg"))),
    ("demo-bowl", "Demo Rice & Bowl", "Brovary", 50.5111, 30.7909, "Bowls", "rice.jpg",
     (("Chicken rice bowl", "8.50", "rice.jpg"), ("Seafood bowl", "12.00", "seafood.jpg"))),
    ("demo-seafood", "Demo Seafood Cafe", "Kharkiv", 49.9935, 36.2304, "Seafood", "seafood.jpg",
     (("Seafood platter", "14.00", "seafood.jpg"), ("Chicken rice", "9.00", "rice.jpg"))),
)

@transaction.atomic
def seed_demo():
    if not settings.FOODONLINE_SQLITE_DEMO:
        raise RuntimeError("Demo seed requires explicit FOODONLINE_SQLITE_DEMO mode.")
    for asset in ASSETS.values():
        if not (settings.BASE_DIR / asset).is_file():
            raise RuntimeError("Missing bundled demo asset: " + asset)
    for slug, name, city, lat, lng, category_name, photo, foods in RESTAURANTS:
        user, created = User.objects.get_or_create(
            email=slug + "@example.invalid",
            defaults={"username": slug, "first_name": "Demo", "last_name": "Restaurant",
                      "role": User.RESTAURANT, "is_active": True},
        )
        if created:
            user.set_unusable_password()
            user.save(update_fields=["password"])
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.city = city
        profile.country = "Ukraine"
        profile.state = "Kharkiv" if city == "Kharkiv" else "Kyiv"
        profile.address = city + " (demo location)"
        profile.latitude, profile.longitude = str(lat), str(lng)
        profile.profile_picture = "demo/" + photo
        profile.cover_picture = "demo/cover.jpg"
        profile.save()
        vendor, _ = Vendor.objects.get_or_create(
            vendor_slug=slug,
            defaults={"user": user, "user_profile": profile, "vendor_name": name,
                      "is_approved": True, "vendor_license": ""},
        )
        category, _ = Category.objects.get_or_create(
            slug=slug + "-menu",
            defaults={"vendor": vendor, "category_name": category_name},
        )
        for index, (title, price, image) in enumerate(foods, 1):
            FoodItem.objects.get_or_create(
                vendor=vendor, slug=f"{slug}-{index}",
                defaults={"category": category, "food_title": title,
                          "description": "Sample menu item for the portfolio demo.",
                          "price": price, "image": "demo/" + image, "is_available": True},
            )
        for day in range(1, 8):
            OpeningHour.objects.get_or_create(vendor=vendor, day=day,
                                             from_hour="09:00 AM", to_hour="11:00 PM")
    print("DEMO_SEED_OK restaurants=4 foods=8")
