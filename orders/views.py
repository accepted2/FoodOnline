import simplejson  as json
from django.contrib.sites.shortcuts import get_current_site
from django.http import HttpResponse,JsonResponse

from django.shortcuts import render, redirect

from marketplace.models import Cart, Tax
from marketplace.context_processors import get_cart_amounts
from menu.models import FoodItem
from orders.forms import OrderForm
from orders.models import Order, Payment, OrderedFood
from orders.utils import generate_order_number,order_total_by_vendor
from accounts.utils import send_notification
from django.contrib.auth.decorators import login_required
# Create your views here.

@login_required(login_url='login')
def place_order(request):
    cart_items = Cart.objects.filter(user=request.user).order_by('created_at')
    cart_count = cart_items.count()
    if cart_count <= 0:
        return redirect('marketplace')

    vendors_ids = []
    for i in cart_items:
        if i.fooditem.vendor.id not in vendors_ids:
            vendors_ids.append(i.fooditem.vendor.id)

    get_tax = Tax.objects.filter(is_active=True)
    subtotal = 0
    total_data = {}
    k={}
    for i in cart_items:
        fooditem = FoodItem.objects.get(pk=i.fooditem.id, vendor_id__in=vendors_ids)
        v_id = fooditem.vendor.id
        if v_id in k:
            subtotal = k[v_id]
            subtotal += (fooditem.price * i.quantity)
            k[v_id]=subtotal
        else:
            subtotal = (fooditem.price * i.quantity)
            k[v_id]=subtotal
        #Calculate tax_data
        tax_dict = {}
        for i in get_tax:
            tax_type = i.tax_type
            tax_percentage = i.tax_percentage
            tax_amount = round((tax_percentage * subtotal) / 100, 2)
            tax_dict.update({tax_type: {str(tax_percentage): str(tax_amount)}})
        # Construct total_data
        total_data.update({fooditem.vendor.id: {str(subtotal): str(tax_dict)}})




    subtotal = get_cart_amounts(request)['subtotal']
    total_tax = get_cart_amounts(request)['tax']
    grand_total = get_cart_amounts(request)['grand_total']
    tax_data = get_cart_amounts(request)['tax_dict']


    if request.method =='POST':
        form = OrderForm(request.POST)
        if form.is_valid():
            order = Order()
            order.first_name = form.cleaned_data['first_name']
            order.last_name = form.cleaned_data['last_name']
            order.phone = form.cleaned_data['phone']
            order.email = form.cleaned_data['email']
            order.address = form.cleaned_data['address']
            order.country = form.cleaned_data['country']
            order.state = form.cleaned_data['state']
            order.city = form.cleaned_data['city']
            order.pin_code = form.cleaned_data['pin_code']
            order.user = request.user
            order.total = grand_total
            order.tax_data = json.dumps(tax_data)
            order.total_data = json.dumps(total_data)
            order.total_tax = total_tax
            order.payment_method = request.POST['payment_method']
            order.save() # order id/pk generated
            order.order_number = generate_order_number(order.id)
            order.vendors.add(*vendors_ids)
            order.save()
            context = {
                'order': order,
                'cart_items': cart_items,
            }
            return render(request,'orders/place_order.html',context)

        else:
            print(form.errors)

    return render(request,'orders/place_order.html')
@login_required(login_url='login')
def payments(request):
    from django.conf import settings
    from django.http import HttpResponseForbidden
    if settings.FOODONLINE_SQLITE_DEMO:
        return HttpResponseForbidden('Real payments are disabled in the demo.')
    # check if request is ajax or not

    if request.META.get('HTTP_X_REQUESTED_WITH') == 'XMLHttpRequest' and request.method == 'POST':
        # STORE THE PAYMENT DETAILS IN THE PAYMENT MODEL
        order_number = request.POST.get('order_number')
        transaction_id = request.POST.get('transaction_id')
        payment_method = request.POST.get('payment_method')
        status = request.POST.get('status')

        order = Order.objects.get(user=request.user, order_number=order_number)
        payment = Payment(
            user = request.user,
            transaction_id = transaction_id,
            payment_method = payment_method,
            amount = order.total,
            status = status,
        )
        payment.save()
        # UPDATE THE ORDER MODEL
        order.payment = payment
        order.is_ordered = True
        order.save()

        # MOVE THE CART ITEMS TO ORDERED FOOD MODEL
        cart_items = Cart.objects.filter(user= request.user)
        for item in cart_items:
            ordered_food = OrderedFood()
            ordered_food.order = order
            ordered_food.payment = payment
            ordered_food.user = request.user
            ordered_food.fooditem = item.fooditem
            ordered_food.quantity = item.quantity
            ordered_food.price = item.fooditem.price
            ordered_food.amount = item.fooditem.price * item.quantity #total amount
            ordered_food.save()


        # SEND ORDER CONFIRMATION EMAIL TO THE CUSTOMER
        mail_subject = 'Thank you for ordering with us'
        mail_template = 'orders/order_confirmation_email.html'
        ordered_food = OrderedFood.objects.filter(order=order)
        customer_subtotal = 0
        for item in ordered_food:
            customer_subtotal += (item.price *item.quantity)
        tax_data = json.loads(order.tax_data)

        context = {
            'user': request.user,
            'order': order,
            'to_email': order.email,
            'ordered_food':ordered_food,
            'domain': get_current_site(request),
            'customer_subtotal':customer_subtotal,
            'tax_data':tax_data,
        }
        send_notification(mail_subject=mail_subject,mail_template=mail_template,context=context)

        # SEND ORDER RECEIVED EMAIL TO THE VENDOR
        mail_subject = 'You have received a new order'
        mail_template = 'orders/new_order_received.html'
        to_emails = []
        for i in cart_items:
            if i.fooditem.vendor.user.email not in to_emails:
                to_emails.append(i.fooditem.vendor.user.email)

                ordered_food_to_vendor = OrderedFood.objects.filter(order=order,fooditem__vendor=i.fooditem.vendor)

            context = {
                'order': order,
                'to_email': i.fooditem.vendor.user.email,
                'ordered_food_to_vendor':ordered_food_to_vendor,
                'vendor_subtotal': order_total_by_vendor(order,i.fooditem.vendor.id)['subtotal'],
                'tax_data': order_total_by_vendor(order,i.fooditem.vendor.id)['tax_dict'],
                'vendor_grand_total': order_total_by_vendor(order, i.fooditem.vendor.id)['subtotal'],

            }

            send_notification(mail_subject=mail_subject, mail_template=mail_template, context=context)

        # CLEAR THE CART IF THE PAYMENT IS SUCCESS
        # cart_items.delete()


        # RETURN BACK O AJAX WITH THE STATUS SUCCESS OR FAILURE
        response = {
            'order_number': order_number,
            'transaction_id': transaction_id,
        }
        return JsonResponse(response)
    return HttpResponse('Payment view')

@login_required(login_url='login')
def order_complete(request):
    order_number = request.GET.get('order_no')
    transaction_id = request.GET.get('trans_id')
    try:
        order = Order.objects.get(order_number=order_number, payment__transaction_id=transaction_id, is_ordered=True,user=request.user)
        ordered_food = OrderedFood.objects.filter(order=order)
        formatted_order_date = order.created_at.strftime('%B %d, %Y, %I:%M %p')
        subtotal = 0
        for item in ordered_food:
            subtotal += (item.price * item.quantity)

        tax_data = json.loads(order.tax_data)
        print(tax_data)
        context = {
            'order':order,
            'ordered_food': ordered_food,
            'formatted_order_date': formatted_order_date,
            'subtotal':subtotal,
            'tax_data': tax_data,
        }
        return render(request, 'orders/order_complete.html',context)
    except Exception as e:
        print(f"Error: {e}")
        return redirect('home')

from django.views.decorators.http import require_POST
from django.db import transaction
from django.urls import reverse
from urllib.parse import urlencode

@login_required(login_url='login')
@require_POST
@transaction.atomic
def demo_complete(request):
    from django.conf import settings
    from django.http import HttpResponseForbidden
    from django.shortcuts import get_object_or_404
    from django.contrib import messages
    from decimal import Decimal
    import uuid
    if not settings.FOODONLINE_SQLITE_DEMO:
        return HttpResponseForbidden("Simulation is only available in the isolated demo.")
    order=get_object_or_404(Order.objects.select_for_update(),user=request.user,order_number=request.POST.get("order_number"),is_ordered=False)
    items=list(Cart.objects.filter(user=request.user).select_related("fooditem__vendor"))
    amounts=get_cart_amounts(request)
    vendors={item.fooditem.vendor_id for item in items}
    if not items or abs(Decimal(str(order.total))-Decimal(str(amounts["grand_total"])))>Decimal("0.005") or vendors!=set(order.vendors.values_list("id",flat=True)) or any(not item.fooditem.is_available or not item.fooditem.vendor.is_approved for item in items):
        messages.error(request,"Your basket changed. Please review it again.")
        return redirect("cart")
    payment=Payment.objects.create(user=request.user,transaction_id="demo-"+uuid.uuid4().hex,payment_method="Demo (no charge)",amount="0.00",status="SIMULATED")
    for item in items:
        OrderedFood.objects.create(order=order,payment=payment,user=request.user,fooditem=item.fooditem,quantity=item.quantity,price=item.fooditem.price,amount=item.fooditem.price*item.quantity)
    order.payment=payment
    order.payment_method="Demo (no charge)"
    order.is_ordered=True
    order.status="Completed"
    order.save(update_fields=["payment","payment_method","is_ordered","status","updated_at"])
    Cart.objects.filter(pk__in=[i.pk for i in items]).delete()
    return redirect(reverse("order_complete")+"?"+urlencode({"order_no":order.order_number,"trans_id":payment.transaction_id}))
