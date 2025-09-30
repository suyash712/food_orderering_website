# order/views.py
from django.shortcuts import render, get_object_or_404
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from .models import Order, Vendor
from .services.order_service import OrderService
import json
import logging

logger = logging.getLogger(__name__)
order_service = OrderService()

def home(request):
    return render(request,'order/home.html')

@csrf_exempt
@require_POST
@csrf_exempt
@require_POST
def twilio_webhook(request):
    """
    Webhook endpoint for Twilio to post WhatsApp messages
    """
    print("\n" + "="*60)
    print("TWILIO WEBHOOK RECEIVED")
    print("="*60)
    
    try:
        # Log ALL POST data
        print("Full POST data:")
        for key, value in request.POST.items():
            print(f"  {key}: {value}")
        
        # Extract the message and number from Twilio request
        from_number = request.POST.get('From', '')
        message_body = request.POST.get('Body', '')
        
        print(f"\nExtracted Data:")
        print(f"  From: {from_number}")
        print(f"  Body: {message_body}")
        
        if not from_number or not message_body:
            print("ERROR: Missing from_number or message_body")
            logger.error("Missing parameters in Twilio webhook")
            return HttpResponse("Missing parameters", status=400)
        
        # Import here to avoid circular imports
        from .services.order_service import OrderService
        print("\nInitializing OrderService...")
        order_service = OrderService()
        
        # Process the incoming message
        print("Calling process_whatsapp_message...")
        order = order_service.process_whatsapp_message(from_number, message_body)
        
        if order:
            print(f"\n✓ SUCCESS! Order created: {order.order_id}")
            logger.info(f"Order created successfully: {order.order_id}")
            
            # Return a TwiML response
            from twilio.twiml.messaging_response import MessagingResponse
            response = MessagingResponse()
            response.message(f"✅ Order #{order.order_id} received!")
            return HttpResponse(str(response), content_type='text/xml')
        else:
            print("\n✗ FAILED to create order")
            logger.error("Failed to create order")
            
            # Return error TwiML response
            from twilio.twiml.messaging_response import MessagingResponse
            response = MessagingResponse()
            response.message("❌ Could not process order. Please check format.")
            return HttpResponse(str(response), content_type='text/xml')
            
    except Exception as e:
        print(f"\n✗ EXCEPTION: {str(e)}")
        import traceback
        print(traceback.format_exc())
        logger.error(f"Error in twilio webhook: {str(e)}", exc_info=True)
        return HttpResponse("Server error", status=500)
from collections import defaultdict

def order_history(request):
    """
    Dashboard view showing all orders grouped by delivery date
    """
    orders = Order.objects.all().order_by('-delivery_date')  # Order by delivery_date DESC

    grouped_orders = defaultdict(list)
    for order in orders:
        delivery_date = order.delivery_date  # No localtime needed
        grouped_orders[delivery_date].append(order)

    # Sort the grouped orders by date DESC
    sorted_grouped_orders = dict(sorted(grouped_orders.items(), reverse=True))

    return render(request, 'order/order_history.html', {
        'grouped_orders': sorted_grouped_orders
    })

def order_detail(request, order_id):
    """
    Detail view for a specific order
    """
    order = get_object_or_404(Order, order_id=order_id)
    return render(request, 'order/order_detail.html', {'order': order})

# views.py

from django.shortcuts import render
from django.http import JsonResponse
from .models import Vendor

def vendor_list(request):
    vendors = Vendor.objects.all()
    return render(request, 'order/add_vendor.html', {'vendors': vendors})

def add_vendor(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        phone_number = request.POST.get('phone_number')
        address = request.POST.get('address')
        email = request.POST.get('email')
        central_kitchen_number = request.POST.get('central_kitchen_number')

        vendor = Vendor.objects.create(
            name=name,
            phone_number=phone_number,
            address=address,
            email=email,
            central_kitchen_number=central_kitchen_number
        )

        # Return vendor data to auto-update frontend
        data = {
            'id': vendor.id,
            'name': vendor.name,
            'phone_number': vendor.phone_number,
            'address': vendor.address or '',
            'email': vendor.email or '',
            'central_kitchen_number': vendor.central_kitchen_number or '',
        }

        return JsonResponse({'vendor': data})

    return JsonResponse({'error': 'Invalid request'}, status=400)
    

from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.shortcuts import render

@csrf_exempt
def test_whatsapp(request):
    """Test endpoint for manual testing of WhatsApp message processing"""
    result = None
    
    if request.method == 'POST':
        # Simulate Twilio webhook data
        from_number = request.POST.get('From', '')
        message_body = request.POST.get('Body', '')
        
        if from_number and message_body:
            # Process the message
            from .services.order_service import OrderService
            order_service = OrderService()
            order = order_service.process_whatsapp_message(from_number, message_body)
            
            if order:
                result = f"Success! Order processed: {order.order_id}"
            else:
                result = "Failed to process order. Check logs for details."
    
    # Get all vendors for the dropdown
    from .models import Vendor
    vendors = Vendor.objects.all()
    
    return render(request, 'order/test_whatsapp.html', {
        'vendors': vendors,
        'result': result
    })    
from collections import defaultdict


def orders_by_date(request):
    orders = Order.objects.all().order_by('-created_at')  # latest first

    grouped_orders = defaultdict(list)
    for order in orders:
        order_date = order.created_at.date()
        grouped_orders[order_date].append(order)

    # convert to sorted list of tuples for template rendering
    sorted_grouped_orders = sorted(grouped_orders.items(), reverse=True)

    return render(request, 'order/orders_by_date.html', {'grouped_orders': sorted_grouped_orders})


def orders_by_delivery_date(request):
    grouped_orders = defaultdict(list)
    
    orders = Order.objects.all().order_by('-delivery_date', '-created_at')
    
    for order in orders:
        grouped_orders[order.delivery_date].append(order)

    # Sort dates descending
    sorted_grouped_orders = dict(sorted(grouped_orders.items(), reverse=True))

    return render(request, 'order/orders_by_date.html', {
        'grouped_orders': sorted_grouped_orders
    })

from django.shortcuts import render
from django.utils.timezone import localdate, timedelta
from .models import FoodItem

def tomorrow_menu_view(request):
    tomorrow = localdate() + timedelta(days=1)
    items = FoodItem.objects.prefetch_related('hotels').all()

    return render(request, 'order/tomorrow_menu.html', {
        'items': items,
        'tomorrow': tomorrow
    })

from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.utils import timezone
from datetime import timedelta
from .models import FoodItem, Hotel, Order, OrderItem, Vendor
from .services.twilio_service import TwilioService

def place_order(request):
    """
    View to display available food items for tomorrow
    """
    # Get tomorrow's date
    tomorrow = timezone.now().date() + timedelta(days=1)
    
    # Get all available food items
    food_items = FoodItem.objects.all().prefetch_related('hotels')
    
    # Only show items that have at least one hotel
    available_items = [item for item in food_items if item.hotels.exists()]
    
    return render(request, 'order/place_order.html', {
        'food_items': available_items,
        'tomorrow': tomorrow,
    })

def get_hotels_for_item(request, item_id):
    """
    AJAX endpoint to get hotels that serve a specific food item
    """
    food_item = get_object_or_404(FoodItem, id=item_id)
    hotels = food_item.hotels.all()
    
    hotels_data = [{'id': hotel.id, 'name': hotel.name} for hotel in hotels]
    
    return JsonResponse({'hotels': hotels_data})

def submit_order(request):

    """
    Endpoint to submit an order and send WhatsApp message to the hotel
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    try:
        # Get form data
        food_item_id = request.POST.get('food_item_id')
        hotel_id = request.POST.get('hotel_id')
        quantity = int(request.POST.get('quantity', 1))
        customer_name = request.POST.get('customer_name')
        customer_phone = request.POST.get('customer_phone')
        
        # Validate data
        if not all([food_item_id, hotel_id, customer_name, customer_phone]):
            return JsonResponse({'error': 'All fields are required'}, status=400)
        
        # Get objects
        food_item = get_object_or_404(FoodItem, id=food_item_id)
        hotel = get_object_or_404(Hotel, id=hotel_id)
        
        # Get or create a customer vendor record
        vendor, created = Vendor.objects.get_or_create(
            phone_number=customer_phone,
            defaults={'name': customer_name}
        )
        
        # Calculate delivery date (tomorrow)
        tomorrow = timezone.now().date() + timedelta(days=1)
        
        # Create order
        order_message = f"Order for {quantity} {food_item.name} from {customer_name} ({customer_phone})"
        order = Order.objects.create(
            vendor=vendor,
            delivery_date=tomorrow,
            status='pending',
            raw_message=order_message
        )
        
        # Create order item
        OrderItem.objects.create(
            order=order,
            food_item=food_item,
            quantity=quantity,
            hotel=hotel
        )
        
        # Send WhatsApp message to hotel
        twilio_service = TwilioService()
        message = f"New order #{order.order_id}!\n\n{quantity} x {food_item.name}\nFor: {customer_name}\nContact: {customer_phone}\nDelivery: {tomorrow.strftime('%Y-%m-%d')}"
        
        # Send message to hotel
        twilio_service.send_message(hotel.phone_number, message)
        
        return JsonResponse({
            'success': True,
            'order_id': str(order.order_id),
            'message': 'Order placed successfully!'
        })
        
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Error creating order: {str(e)}")
        return JsonResponse({'error': str(e)}, status=500)


# views.py
from django.shortcuts import render, redirect
from .models import Hotel

def hotel_list(request):
    hotels = Hotel.objects.all().order_by('-created_at')
    return render(request, 'order/hotel_list.html', {'hotels': hotels})

def add_hotel(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        address = request.POST.get('address')
        phone_number = request.POST.get('phone_number')

        if name and address and phone_number:
            Hotel.objects.create(name=name, address=address, phone_number=phone_number)
        return redirect('hotel_list')


# order/views.py
from django.shortcuts import render
from .models import Vendor, Hotel, Order, OrderItem
from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth
import json

def dashboard(request):
    total_orders = Order.objects.count()
    total_vendors = Vendor.objects.count()
    total_hotels = Hotel.objects.count()
    total_items_ordered = OrderItem.objects.aggregate(total=Sum('quantity'))['total'] or 0

    # Orders per month (for line/bar chart)
    orders_by_month = (
        Order.objects.annotate(month=TruncMonth('created_at'))
        .values('month')
        .annotate(count=Count('id'))
        .order_by('month')
    )
    orders_month_labels = [o['month'].strftime('%b %Y') for o in orders_by_month]
    orders_month_data = [o['count'] for o in orders_by_month]

    # Order Status distribution (for pie chart)
    status_distribution = (
        Order.objects.values('status')
        .annotate(count=Count('id'))
        .order_by('status')
    )
    status_labels = [s['status'].capitalize() for s in status_distribution]
    status_data = [s['count'] for s in status_distribution]

    # Top 5 Food Items ordered (for bar chart)
    top_items = (
        OrderItem.objects.values('food_item__name')
        .annotate(total_quantity=Sum('quantity'))
        .order_by('-total_quantity')[:5]
    )
    item_labels = [i['food_item__name'] for i in top_items]
    item_data = [i['total_quantity'] for i in top_items]

    context = {
        'total_orders': total_orders,
        'total_vendors': total_vendors,
        'total_hotels': total_hotels,
        'total_items_ordered': total_items_ordered,
        'orders_month_labels': json.dumps(orders_month_labels),
        'orders_month_data': json.dumps(orders_month_data),
        'status_labels': json.dumps(status_labels),
        'status_data': json.dumps(status_data),
        'item_labels': json.dumps(item_labels),
        'item_data': json.dumps(item_data),
    }
    return render(request, 'order/dashboard.html', context)


from django.shortcuts import render, get_object_or_404, redirect
from django.http import HttpResponse, JsonResponse, FileResponse
from django.core.files.storage import default_storage
from django.utils import timezone
from django.contrib import messages
from django.db.models import Count
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from datetime import datetime, timedelta
import json
import logging

from .models import Order, OrderItem, Vendor, FoodItem, Hotel
from .services.order_service import OrderService
from .services.batch_order_service import BatchOrderService

logger = logging.getLogger(__name__)

def dashboard(request):
    """
    Display the order dashboard with orders grouped by delivery date
    """
    # Get all orders
    orders = Order.objects.all().select_related('vendor').prefetch_related('items')
    
    # Group orders by delivery date
    grouped_orders = {}
    for order in orders:
        delivery_date = order.delivery_date
        if delivery_date not in grouped_orders:
            grouped_orders[delivery_date] = []
        grouped_orders[delivery_date].append(order)
    
    # Sort dates in reverse order (newest first)
    sorted_groups = {k: grouped_orders[k] for k in sorted(grouped_orders.keys(), reverse=True)}
    
    return render(request, 'order/dashboard.html', {
        'grouped_orders': sorted_groups,
        'page_title': 'Order Dashboard'
    })

# The views provided earlier in the prompt
@require_POST
def send_orders_to_kitchen(request, date):
    """
    View to manually send orders to the kitchen for a specific date
    """
    try:
        # Convert date string to date object
        delivery_date = datetime.strptime(date, '%Y-%m-%d').date()
        
        # Process the orders
        batch_service = BatchOrderService()
        success, message = batch_service.send_manual_batch(delivery_date)
        
        if success:
            messages.success(request, message)
            return JsonResponse({
                'success': True,
                'message': message
            })
        else:
            messages.error(request, message)
            return JsonResponse({
                'success': False,
                'message': message
            }, status=400)
    except Exception as e:
        messages.error(request, f"Error sending orders: {str(e)}")
        return JsonResponse({
            'success': False,
            'message': f"Error sending orders: {str(e)}"
        }, status=500)

def download_order_pdf(request, date):
    """
    View to download a PDF of orders for a specific date
    """
    try:
        # Convert date string to date object
        delivery_date = datetime.strptime(date, '%Y-%m-%d').date()
        
        # Get path to the PDF file
        pdf_path = f'batch_orders/orders_{date}.pdf'
        
        # Check if the file exists
        if default_storage.exists(pdf_path):
            file = default_storage.open(pdf_path)
            response = FileResponse(file, content_type='application/pdf')
            response['Content-Disposition'] = f'attachment; filename="orders_{date}.pdf"'
            return response
        else:
            # If not exists, generate it on the fly
            orders = Order.objects.filter(
                delivery_date=delivery_date
            ).prefetch_related('items', 'items__food_item', 'items__hotel', 'vendor')
            
            if not orders.exists():
                messages.warning(request, f"No orders found for {date}")
                return redirect('dashboard')
            
            batch_service = BatchOrderService()
            pdf_file = batch_service.generate_order_pdf(orders, delivery_date)
            
            response = HttpResponse(pdf_file.getvalue(), content_type='application/pdf')
            response['Content-Disposition'] = f'attachment; filename="orders_{date}.pdf"'
            return response
    except Exception as e:
        messages.error(request, f"Error generating PDF: {str(e)}")
        return redirect('dashboard')



from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.shortcuts import get_object_or_404
from django.contrib import messages
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

@require_POST
def send_orders_to_kitchen(request, date):
    """
    View to manually send orders to the kitchen for a specific date
    """
    try:
        # Convert date string to date object
        delivery_date = datetime.strptime(date, '%Y-%m-%d').date()
        logger.info(f"Manually sending orders for date: {delivery_date}")
        
        # Import the batch service
        from .services.batch_order_service import BatchOrderService
        batch_service = BatchOrderService()
        
        # Process the orders
        success, message = batch_service.send_manual_batch(delivery_date)
        
        if success:
            logger.info(f"Successfully sent orders: {message}")
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                # If AJAX request
                return JsonResponse({
                    'success': True,
                    'message': message
                })
            else:
                messages.success(request, message)
                return redirect('order_history')  # Or whatever your main order view is
        else:
            logger.error(f"Failed to send orders: {message}")
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                # If AJAX request
                return JsonResponse({
                    'success': False,
                    'message': message
                }, status=400)
            else:
                messages.error(request, message)
                return redirect('order_history')
    except Exception as e:
        error_message = f"Error sending orders: {str(e)}"
        logger.error(error_message)
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            # If AJAX request
            return JsonResponse({
                'success': False,
                'message': error_message
            }, status=500)
        else:
            messages.error(request, error_message)
            return redirect('order_history')        
        



from django.shortcuts import render
from .models import Vendor, Hotel, Order, OrderItem, FoodItem
from django.db.models import Count, Sum, Avg, Q
from django.db.models.functions import TruncMonth, TruncWeek, TruncDay
from django.utils import timezone
from datetime import timedelta
import json

def analytics_dashboard(request):
    """Enhanced analytics dashboard with comprehensive order analysis"""
    
    # Get date range for filtering. If both dates provided, filter; otherwise show all-time.
    date_from_str = request.GET.get('date_from') or ''
    date_to_str = request.GET.get('date_to') or ''

    if date_from_str and date_to_str:
        # Filtered range
        orders_qs = Order.objects.filter(delivery_date__range=[date_from_str, date_to_str])
        order_items_qs = OrderItem.objects.filter(order__delivery_date__range=[date_from_str, date_to_str])
        total_vendors = Vendor.objects.filter(orders__delivery_date__range=[date_from_str, date_to_str]).distinct().count()
        total_hotels = Hotel.objects.filter(orderitem__order__delivery_date__range=[date_from_str, date_to_str]).distinct().count()
        date_range_label = f"{date_from_str} to {date_to_str}"
    else:
        # All-time defaults
        orders_qs = Order.objects.all()
        order_items_qs = OrderItem.objects.all()
        total_vendors = Vendor.objects.count()
        total_hotels = Hotel.objects.count()
        date_range_label = "All time"
    
    # ===== KPI METRICS =====
    total_orders = orders_qs.count()
    total_items_ordered = order_items_qs.aggregate(total=Sum('quantity'))['total'] or 0
    
    # Average order size
    avg_items_per_order = order_items_qs.values('order').annotate(
        total=Sum('quantity')
    ).aggregate(avg=Avg('total'))['avg'] or 0
    
    # Orders by status
    pending_orders = orders_qs.filter(status='pending').count()
    completed_orders = orders_qs.filter(status='delivered').count()
    
    # ===== ORDERS OVER TIME =====
    orders_by_day = (
        orders_qs.annotate(day=TruncDay('created_at'))
        .values('day')
        .annotate(count=Count('id'))
        .order_by('day')
    )
    orders_day_labels = [o['day'].strftime('%d %b') for o in orders_by_day]
    orders_day_data = [o['count'] for o in orders_by_day]
    
    # Orders per month
    orders_by_month = (
        orders_qs.annotate(month=TruncMonth('created_at'))
        .values('month')
        .annotate(count=Count('id'))
        .order_by('month')
    )
    orders_month_labels = [o['month'].strftime('%b %Y') for o in orders_by_month]
    orders_month_data = [o['count'] for o in orders_by_month]

    # ===== ORDER STATUS DISTRIBUTION =====
    status_distribution = (
        orders_qs.values('status')
        .annotate(count=Count('id'))
        .order_by('-count')
    )
    status_labels = [s['status'].replace('_', ' ').title() for s in status_distribution]
    status_data = [s['count'] for s in status_distribution]

    # ===== TOP FOOD ITEMS =====
    top_items = (
        order_items_qs.values('food_item__name')
        .annotate(total_quantity=Sum('quantity'), order_count=Count('order', distinct=True))
        .order_by('-total_quantity')[:10]
    )
    item_labels = [i['food_item__name'] for i in top_items]
    item_data = [i['total_quantity'] for i in top_items]
    item_order_counts = [i['order_count'] for i in top_items]

    # ===== VENDOR PERFORMANCE =====
    vendor_performance = (
        orders_qs.values('vendor__name')
        .annotate(
            total_orders=Count('id'),
            total_items=Sum('items__quantity')
        )
        .order_by('-total_orders')[:10]
    )
    vendor_labels = [v['vendor__name'] for v in vendor_performance]
    vendor_orders = [v['total_orders'] for v in vendor_performance]
    vendor_items = [v['total_items'] or 0 for v in vendor_performance]

    # ===== HOTEL DEMAND =====
    hotel_demand = (
        order_items_qs.values('hotel__name')
        .annotate(
            total_items=Sum('quantity'),
            order_count=Count('order', distinct=True)
        )
        .order_by('-total_items')[:10]
    )
    hotel_labels = [h['hotel__name'] for h in hotel_demand]
    hotel_items = [h['total_items'] for h in hotel_demand]
    hotel_orders = [h['order_count'] for h in hotel_demand]

    # ===== FOOD ITEMS BY HOTEL =====
    # Get distribution of which hotels order which items most
    hotel_item_matrix = (
        order_items_qs.values('hotel__name', 'food_item__name')
        .annotate(total=Sum('quantity'))
        .order_by('-total')[:20]
    )

    # ===== DELIVERY DATE ANALYSIS =====
    upcoming_deliveries = (
        Order.objects.filter(delivery_date__gte=timezone.now().date())
        .values('delivery_date')
        .annotate(count=Count('id'), total_items=Sum('items__quantity'))
        .order_by('delivery_date')[:7]
    )
    delivery_labels = [d['delivery_date'].strftime('%d %b') for d in upcoming_deliveries]
    delivery_counts = [d['count'] for d in upcoming_deliveries]
    delivery_items = [d['total_items'] or 0 for d in upcoming_deliveries]

    # ===== ORDER COMPLETION RATE =====
    completion_rate = 0
    if total_orders > 0:
        completion_rate = round((completed_orders / total_orders) * 100, 1)

    context = {
        # KPIs
        'total_orders': total_orders,
        'total_vendors': total_vendors,
        'total_hotels': total_hotels,
        'total_items_ordered': total_items_ordered,
        'avg_items_per_order': round(avg_items_per_order, 1),
        'pending_orders': pending_orders,
        'completed_orders': completed_orders,
        'completion_rate': completion_rate,
        
        # Time series
        'orders_day_labels': json.dumps(orders_day_labels),
        'orders_day_data': json.dumps(orders_day_data),
        'orders_month_labels': json.dumps(orders_month_labels),
        'orders_month_data': json.dumps(orders_month_data),
        
        # Status
        'status_labels': json.dumps(status_labels),
        'status_data': json.dumps(status_data),
        
        # Food items
        'item_labels': json.dumps(item_labels),
        'item_data': json.dumps(item_data),
        'item_order_counts': json.dumps(item_order_counts),
        
        # Vendors
        'vendor_labels': json.dumps(vendor_labels),
        'vendor_orders': json.dumps(vendor_orders),
        'vendor_items': json.dumps(vendor_items),
        
        # Hotels
        'hotel_labels': json.dumps(hotel_labels),
        'hotel_items': json.dumps(hotel_items),
        'hotel_orders': json.dumps(hotel_orders),
        
        # Deliveries
        'delivery_labels': json.dumps(delivery_labels),
        'delivery_counts': json.dumps(delivery_counts),
        'delivery_items': json.dumps(delivery_items),
        
        # Filters
        'date_from': date_from_str,
        'date_to': date_to_str,
        'date_range_label': date_range_label,
    }
    
    return render(request, 'order/analytics_dashboard.html', context)        

@require_POST
def send_single_order(request, order_id):
    """Send a single order to its vendor's central kitchen WhatsApp number and mark as sent."""
    try:
        order = get_object_or_404(Order, order_id=order_id)
        if order.batch_sent:
            return JsonResponse({'success': True, 'already': True, 'message': 'Order already sent.'})

        vendor = order.vendor
        kitchen_number = vendor.central_kitchen_number
        if not kitchen_number:
            return JsonResponse({'success': False, 'message': 'Vendor has no kitchen number.'}, status=400)

        items = [{'name': it.food_item.name, 'quantity': it.quantity} for it in order.items.all()]
        order_details = {
            'delivery_date': order.delivery_date.strftime('%Y-%m-%d'),
            'items': items
        }

        twilio = TwilioService()
        ok = twilio.forward_to_central_kitchen(kitchen_number, vendor.name, str(order.order_id), order_details)
        if not ok:
            return JsonResponse({'success': False, 'message': 'Failed to send via WhatsApp.'}, status=500)

        order.batch_sent = True
        order.save(update_fields=['batch_sent'])
        return JsonResponse({'success': True, 'message': 'Order sent successfully.'})
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error(f"Error in send_single_order: {e}")
        return JsonResponse({'success': False, 'message': str(e)}, status=500)