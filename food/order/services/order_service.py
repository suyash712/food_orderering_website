# order/services/order_service.py
from ..models import Vendor, Order, OrderItem, FoodItem, Hotel
from .gemini_service import GeminiService
from .twilio_service import TwilioService
from django.db import transaction
from django.utils import timezone  # ADD THIS IMPORT
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class OrderService:
    def __init__(self):
        self.gemini_service = GeminiService()
        self.twilio_service = TwilioService()
    
    def process_whatsapp_message(self, phone_number, message_body):
        """
        Process an incoming WhatsApp message and create an order
        
        Args:
            phone_number (str): The phone number that sent the message
            message_body (str): The content of the WhatsApp message
            
        Returns:
            Order: The created order object or None if processing failed
        """
        try:
            # Remove the WhatsApp prefix if present
            clean_number = phone_number.replace('whatsapp:', '').strip()
            
            # Ensure phone number has country code format (e.g., +919876543210)
            if not clean_number.startswith('+'):
                logger.warning(f"Phone number {clean_number} doesn't have country code. Adding +91 for India.")
                clean_number = f'+91{clean_number}'
            
            logger.info(f"Processing order from: {clean_number}")
            
            # Find the vendor based on phone number
            try:
                vendor = Vendor.objects.get(phone_number=clean_number)
                logger.info(f"Found vendor: {vendor.name}")
            except Vendor.DoesNotExist:
                logger.error(f"No vendor found with phone number {clean_number}")
                # Create a new vendor automatically
                vendor = Vendor.objects.create(
                    phone_number=clean_number,
                    name=f"Vendor {clean_number}"
                )
                logger.info(f"Created new vendor: {vendor.name}")
            
            # Use Gemini to extract order details
            logger.info(f"Extracting order details from message: {message_body}")
            order_details = self.gemini_service.extract_order_details(message_body, vendor.name)
            
            # Check for errors in extraction
            if "error" in order_details:
                logger.error(f"Gemini extraction error: {order_details['error']}")
            
            if not order_details.get("items") or len(order_details["items"]) == 0:
                logger.error(f"Failed to extract items from message: {message_body}")
                logger.error(f"Order details returned: {order_details}")
                return None
            
            logger.info(f"Extracted order details: {order_details}")
            
            # Create the order
            with transaction.atomic():
                # Convert delivery_date string to date object
                delivery_date = datetime.strptime(order_details["delivery_date"], '%Y-%m-%d').date()
                logger.info(f"Delivery date: {delivery_date}")
                
                # Create the order
                order = Order.objects.create(
                    vendor=vendor,
                    delivery_date=delivery_date,
                    raw_message=message_body,
                    status='pending',
                    batch_sent=False
                )
                logger.info(f"Created order: {order.order_id}")
                
                # Process each item
                default_hotel = Hotel.objects.first()
                
                # Check if default_hotel exists
                if not default_hotel:
                    logger.error("No default hotel found in the database. Please create at least one hotel.")
                    raise ValueError("No hotels available in the system. Please create a hotel in the admin panel.")
                
                logger.info(f"Using default hotel: {default_hotel.name}")
                
                for item_data in order_details["items"]:
                    # Normalize item name to lowercase
                    item_name = item_data["name"].lower().strip()
                    
                    # Find or create the food item
                    food_item, created = FoodItem.objects.get_or_create(name=item_name)
                    
                    if created:
                        logger.info(f"Created new food item: {item_name}")
                    
                    # Add to appropriate hotel
                    if default_hotel not in food_item.hotels.all():
                        food_item.hotels.add(default_hotel)
                    
                    # Create order item
                    order_item = OrderItem.objects.create(
                        order=order,
                        food_item=food_item,
                        quantity=item_data["quantity"],
                        hotel=default_hotel
                    )
                    logger.info(f"Created order item: {item_data['quantity']} x {item_name}")
            
            # Send confirmation to vendor
            logger.info(f"Sending confirmation to vendor: {clean_number}")
            confirmation_sent = self.twilio_service.send_confirmation(
                clean_number,
                str(order.order_id),
                order_details
            )
            
            if not confirmation_sent:
                logger.warning(f"Failed to send confirmation to vendor {clean_number}")
            
            # Check if we should forward the order immediately or wait for batch processing
            today = timezone.now().date()
            
            if delivery_date == today and vendor.central_kitchen_number:
                # For same-day orders, forward immediately
                logger.info(f"Forwarding same-day order to kitchen: {vendor.central_kitchen_number}")
                kitchen_sent = self.twilio_service.forward_to_central_kitchen(
                    vendor.central_kitchen_number,
                    vendor.name,
                    str(order.order_id),
                    order_details
                )
                
                if kitchen_sent:
                    logger.info(f"Same-day order {order.order_id} forwarded immediately to kitchen")
                    order.batch_sent = True
                    order.save(update_fields=['batch_sent'])
                else:
                    logger.warning(f"Failed to forward order to kitchen")
            else:
                # If it's for a future date
                if vendor.central_kitchen_number:
                    logger.info(f"Order {order.order_id} scheduled for batch processing at 8PM")
                else:
                    logger.warning(f"No central kitchen number set for vendor {vendor.name}")
            
            logger.info(f"Order {order.order_id} processed successfully")
            return order
            
        except Exception as e:
            logger.error(f"Error processing WhatsApp message: {str(e)}", exc_info=True)
            return None
    
    def place_web_order(self, food_item_id, hotel_id, quantity, customer_name, customer_phone):
        """
        Place an order from the web interface
        
        Args:
            food_item_id (int): ID of the food item
            hotel_id (int): ID of the hotel
            quantity (int): Quantity ordered
            customer_name (str): Name of the customer
            customer_phone (str): Phone number of the customer
            
        Returns:
            tuple: (bool success, Order object or None, str error_message)
        """
        try:
            # Get or create vendor
            vendor, created = Vendor.objects.get_or_create(
                phone_number=customer_phone,
                defaults={'name': customer_name}
            )
            
            # Get food item and hotel
            try:
                food_item = FoodItem.objects.get(id=food_item_id)
                hotel = Hotel.objects.get(id=hotel_id)
            except (FoodItem.DoesNotExist, Hotel.DoesNotExist) as e:
                return False, None, str(e)
            
            # Get tomorrow's date
            tomorrow = datetime.now().date() + timedelta(days=1)
            
            with transaction.atomic():
                # Create order
                order = Order.objects.create(
                    vendor=vendor,
                    delivery_date=tomorrow,
                    status='pending',
                    batch_sent=False,
                    raw_message=f"Web order from {customer_name} for {quantity} {food_item.name}"
                )
                
                # Create order item
                OrderItem.objects.create(
                    order=order,
                    food_item=food_item,
                    quantity=quantity,
                    hotel=hotel
                )
            
            # Prepare order details for messaging
            order_details = {
                "items": [{"name": food_item.name, "quantity": quantity}],
                "delivery_date": tomorrow.strftime('%Y-%m-%d'),
                "special_instructions": None
            }
            
            # Send confirmation to customer
            self.twilio_service.send_confirmation(
                customer_phone,
                str(order.order_id),
                order_details
            )
            
            # Forward to central kitchen if configured
            if vendor.central_kitchen_number:
                self.twilio_service.forward_to_central_kitchen(
                    vendor.central_kitchen_number,
                    vendor.name,
                    str(order.order_id),
                    order_details
                )
                logger.info(f"Web order {order.order_id} forwarded to central kitchen")
            
            return True, order, None
            
        except Exception as e:
            logger.error(f"Error placing web order: {str(e)}", exc_info=True)
            return False, None, str(e)