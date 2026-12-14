from foodOnline_main.geo import coordinates, nearby_vendors, search_radius
from datetime import date, datetime

from django.contrib.auth.decorators import login_required
from django.db.models import Prefetch, Q
from django.http import HttpResponse,JsonResponse
from django.views.decorators.http import require_POST
from django.db import transaction
from django.shortcuts import render, get_object_or_404, redirect

from accounts.models import UserProfile
from marketplace.context_processors import get_cart_counter, get_cart_amounts
from marketplace.models import Cart
from menu.models import Category, FoodItem
from orders.forms import OrderForm
from vendor.models import Vendor, OpeningHour


# Create your views here.
def marketplace(request):
    vendors = Vendor.objects.filter(is_approved=True, user__is_active=True)
    vendor_count = vendors.count()
    context = {
        'vendors': vendors,
        'vendor_count': vendor_count
    }
    return render(request,'marketplace/listings.html',context)

def vendor_detail(request,vendor_slug):
    vendor = get_object_or_404(Vendor,vendor_slug=vendor_slug,is_approved=True,user__is_active=True)

    categories = Category.objects.filter(vendor=vendor).prefetch_related(
        Prefetch(
            'fooditems',
            queryset= FoodItem.objects.filter(is_available=True)
        )
    )
    opening_hours = OpeningHour.objects.filter(vendor=vendor).order_by('day','-from_hour')
    # CHECH OCURRENT DAY"S OPENING HOURS/
    today_date = date.today()
    today = today_date.isoweekday()
    current_opening_hours = OpeningHour.objects.filter(vendor=vendor,day=today)



    if request.user.is_authenticated:
        cart_items = Cart.objects.filter(user=request.user)
    else:
        cart_items = None
    quantities = {item.fooditem_id:item.quantity for item in cart_items} if cart_items is not None else {}
    for category in categories:
        for food in category.fooditems.all():
            food.cart_quantity = quantities.get(food.pk,0)
    context = {
        'vendor': vendor,
        'categories': categories,
        'cart_items': cart_items,
        'opening_hours':opening_hours,
        'current_opening_hours':current_opening_hours,

    }
    return render(request,'marketplace/vendor_detail.html',context)

@require_POST
@transaction.atomic
def add_to_cart(request,food_id=None):
    if request.user.is_authenticated:
        if request.META.get('HTTP_X_REQUESTED_WITH') == 'XMLHttpRequest':
            # check if foo item exist
            try:
                fooditem = FoodItem.objects.get(id=food_id,is_available=True,vendor__is_approved=True,vendor__user__is_active=True)
                # check if the user has already added that food to the cart
                try:
                    checkCart = Cart.objects.get(user=request.user,fooditem=fooditem)
                    # increase cart quantity
                    checkCart.quantity +=1
                    checkCart.save()
                    return JsonResponse({'status': 'Success', 'message': 'Increased the cart quantity', 'cart_counter': get_cart_counter(request),'qty':checkCart.quantity,'cart_amount':get_cart_amounts(request)})
                except:
                    checkCart = Cart.objects.create(user=request.user,fooditem=fooditem,quantity=1,)
                    return JsonResponse({'status': 'Success', 'message': 'Added the food to the cart','cart_counter': get_cart_counter(request),'qty':checkCart.quantity,'cart_amount':get_cart_amounts(request)})
            except:
                return JsonResponse({'status':'Failed','message':'This food does not exist'})
        else:
            return JsonResponse({'status':'Failed','message':'Invallid request'})

    else:
        return JsonResponse({'status':'login_required','message':'Please login to continue'})


@require_POST
@transaction.atomic
def decrease_cart(request,food_id=None):
    if request.user.is_authenticated:
        if request.META.get('HTTP_X_REQUESTED_WITH') == 'XMLHttpRequest':
            # check if foo item exist
            try:
                fooditem = FoodItem.objects.get(id=food_id)
                # check if the user has already added that food to the cart
                try:
                    checkCart = Cart.objects.get(user=request.user, fooditem=fooditem)

                    if checkCart.quantity > 0:
                        checkCart.quantity -= 1
                        checkCart.save()
                    if checkCart.quantity == 0:
                        checkCart.delete()

                    return JsonResponse({'status': 'Success',
                                         'cart_counter': get_cart_counter(request), 'qty': checkCart.quantity,'cart_amount':get_cart_amounts(request)})
                except:

                    return JsonResponse({'status': 'Failed', 'message': 'You do not have this Item in you  cart'})
            except:
                return JsonResponse({'status': 'Failed', 'message': 'This food does not exist'})
        else:
            return JsonResponse({'status': 'Failed', 'message': 'Invalid request'})

    else:
        return JsonResponse({'status': 'login_required', 'message': 'Please login to continue'})

@login_required(login_url = 'login')
def cart(request):
    cart_items = Cart.objects.filter(user=request.user).order_by('created_at')
    context ={
        'cart_items':cart_items,
    }
    return render(request,'marketplace/cart.html',context)

@require_POST
@transaction.atomic
def delete_cart(request,cart_id):
    if request.user.is_authenticated:
        if request.META.get('HTTP_X_REQUESTED_WITH') == 'XMLHttpRequest':
            try:
                # chaeck if the cart item exist
                cart_item = Cart.objects.get(user=request.user,id=cart_id)
                if cart_item:
                    cart_item.delete()
                    return JsonResponse({'status': 'Success', 'message': 'Cart item has been deleted','cart_counter': get_cart_counter(request),'cart_amount':get_cart_amounts(request)})
            except:
                return JsonResponse({'status': 'Failed', 'message': 'Cart Item does not exist'})
        else:
            return JsonResponse({'status': 'Failed', 'message': 'Invalid request'})


def search(request):
    if "address" not in request.GET:
        return redirect("marketplace")
    address = request.GET.get("address", "")
    keyword = request.GET.get("keyword", "").strip()
    location = coordinates(request.GET.get("lat"), request.GET.get("lng"))
    radius = search_radius(request.GET.get("radius"))
    food_vendors = FoodItem.objects.filter(food_title__icontains=keyword, is_available=True).values_list("vendor", flat=True)
    vendors = Vendor.objects.filter(is_approved=True, user__is_active=True).filter(
        Q(id__in=food_vendors) | Q(vendor_name__icontains=keyword)
    )
    error = ""
    if location is not None and radius is not None:
        vendors = nearby_vendors(vendors, location, radius)
        count = len(vendors)
    elif address.strip():
        vendors, count = [], 0
        error = "Choose a suggested address or use your current location to search by radius."
    else:
        count = vendors.count()
    return render(request, "marketplace/listings.html", {
        "vendors": vendors, "vendor_count": count, "source_location": address, "search_error": error,
    })

@login_required(login_url='login')
def checkout(request):
    cart_items = Cart.objects.filter(user=request.user).order_by('created_at')
    cart_count = cart_items.count()
    if cart_count <=0:
        return redirect('marketplace')

    user_profile = UserProfile.objects.get(user=request.user)
    default_values = {
        'first_name': request.user.first_name,
        'last_name': request.user.last_name,
        'phone': request.user.phone_number,
        'email':request.user.email,
        'address': user_profile.address,
        'country': user_profile.country,
        'state': user_profile.state,
        'city': user_profile.city,
        'pin_code': user_profile.pin_code
    }
    form = OrderForm(initial=default_values)

    context = {
        'form': form,
        'cart_items':cart_items,
    }
    return render(request,'marketplace/checkout.html',context)
