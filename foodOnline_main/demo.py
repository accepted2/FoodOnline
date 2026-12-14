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
    ("Lviv", 49.8397, 24.0297),
    ("Odesa", 46.4825, 30.7233),
    ("Dnipro", 48.4647, 35.0462),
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
    ("demo-roast", "Demo Roast & Grain", "Kharkiv", 49.978, 36.252, "Grill", "chicken.jpg",
     (("Roasted chicken", "12.00", "chicken.jpg"), ("Rice with herbs", "6.00", "rice.jpg"))),
    ("demo-lviv", "Demo Lviv Pizzeria", "Lviv", 49.8397, 24.0297, "Pizza", "pizza.jpg",
     (("Tomato pizza", "9.90", "pizza.jpg"), ("Chicken pizza", "11.00", "pizza.jpg"))),
    ("demo-odesa", "Demo Harbour Kitchen", "Odesa", 46.4825, 30.7233, "Seafood", "seafood.jpg",
     (("Grilled seafood", "15.00", "seafood.jpg"), ("Seafood rice", "12.00", "rice.jpg"))),
    ("demo-dnipro", "Demo Dnipro Street Food", "Dnipro", 48.4647, 35.0462, "Burgers", "burger.jpg",
     (("House burger", "8.00", "burger.jpg"), ("Chicken burger", "9.00", "burger.jpg"))),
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
        profile.state = "Kyiv" if city in ("Kyiv","Kyiv Obolon","Brovary") else city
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
        # A second menu section for additional dishes.
        extras, _ = Category.objects.get_or_create(
            slug=slug + "-extras", defaults={"vendor": vendor, "category_name": "Also on the menu"})
        additional = (("Seasoned chicken", "9.50", "chicken.jpg"), ("Rice bowl", "7.00", "rice.jpg"))
        for index, (title, price, image) in enumerate(foods + additional, 1):
            FoodItem.objects.get_or_create(
                vendor=vendor, slug=f"{slug}-{index}",
                defaults={"category": category if index <= len(foods) else extras, "food_title": title,
                          "description": "Sample menu item for the portfolio demo.",
                          "price": price, "image": "demo/" + image, "is_available": True},
            )
        for day in range(1, 8):
            OpeningHour.objects.get_or_create(vendor=vendor, day=day,
                                             from_hour="09:00 AM", to_hour="11:00 PM")
    print("DEMO_SEED_OK restaurants=8 foods=32")

def verify_demo():
    from django.test import Client
    from django.test.utils import override_settings
    from django.urls import reverse
    with override_settings(ALLOWED_HOSTS=["testserver"]):
        c = Client()
        assert Vendor.objects.filter(vendor_slug__startswith="demo-").count() == 8
        assert FoodItem.objects.filter(vendor__vendor_slug__startswith="demo-").count() == 32
        assert c.get("/").status_code == 200
        assert c.get("/search/", {"address":"Kyiv","lat":50.4501,"lng":30.5234,"radius":5}).status_code == 200
        assert c.get(reverse("vendor_detail", args=["demo-pizza"])).status_code == 200
        assert c.get(reverse("login")).status_code==200
        assert c.get(reverse("registerUser")).status_code==200
        assert c.get(reverse("registerVendor")).status_code==200
        from django.db import transaction
        from orders.models import Order
        from marketplace.models import Cart
        import uuid
        with transaction.atomic():
            try:
                username="smoke-"+uuid.uuid4().hex[:12]
                user=User.objects.create_user(first_name="Demo",last_name="Test",username=username,email=username+"@example.invalid",password=None)
                user.role=User.CUSTOMER;user.is_active=True;user.save(update_fields=["role","is_active"])
                c.force_login(user)
                food=FoodItem.objects.get(slug="demo-pizza-1")
                response=c.post(reverse("add_to_cart",args=[food.pk]),HTTP_X_REQUESTED_WITH="XMLHttpRequest")
                assert response.json()["status"]=="Success"
                assert c.get(reverse("cart")).status_code==200
                assert c.get(reverse("checkout")).status_code==200
                address={"first_name":"Demo","last_name":"Test","email":"smoke@example.invalid","phone":"0000000000","address":"Sample street","city":"Kyiv","state":"Kyiv","country":"Ukraine","pin_code":"01001","payment_method":"PayPal"}
                assert c.post(reverse("place_order"),address).status_code==200
                order=Order.objects.get(user=user)
                result=c.post(reverse("demo_complete"),{"order_number":order.order_number},follow=True)
                assert result.status_code==200 and b"Sample order complete" in result.content
                assert not Cart.objects.filter(user=user).exists()
                assert c.get(reverse("custDashboard")).status_code==200
                print("FOODONLINE_ORDER_FLOW_OK",flush=True)
            finally:
                transaction.set_rollback(True)
        print("DEMO_HTTP_OK",flush=True)


def demo_context(request):
    return {"portfolio_demo":settings.FOODONLINE_SQLITE_DEMO}
