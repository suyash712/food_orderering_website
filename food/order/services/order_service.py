# order/services/order_service.py
from ..models import Vendor, Order, OrderItem, FoodItem, Hotel
from .gemini_service import GeminiService
from .twilio_service import TwilioService
from django.db import transaction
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
            clean_number = phone_number.replace('whatsapp:', '')
            
            # Find the vendor based on phone number
            try:
                vendor = Vendor.objects.get(phone_number=clean_number)
            except Vendor.DoesNotExist:
                logger.error(f"No vendor found with phone number {clean_number}")
                return None
            
            # Use Gemini to extract order details
            order_details = self.gemini_service.extract_order_details(message_body, vendor.name)
            
            if not order_details["items"]:
                logger.error(f"Failed to extract items from message: {message_body}")
                return None
            
            # Create the order
            with transaction.atomic():
                # Convert delivery_date string to date object
                delivery_date = datetime.strptime(order_details["delivery_date"], '%Y-%m-%d').date()
                
                # Create the order
                order = Order.objects.create(
                    vendor=vendor,
                    delivery_date=delivery_date,
                    raw_message=message_body,
                    status='pending',
                    # Orders are not sent as part of a batch by default
                    batch_sent=False
                )
                
                # Process each item
                default_hotel = Hotel.objects.first()  # Default hotel if specific one not mentioned
                
                # Check if default_hotel exists, if not handle the error properly
                if not default_hotel:
                    logger.error("No default hotel found in the database. Please create at least one hotel.")
                    raise ValueError("No hotels available in the system")
                
                for item_data in order_details["items"]:
                    # Find or create the food item
                    food_item, _ = FoodItem.objects.get_or_create(name=item_data["name"].lower())
                    
                    # Add to appropriate hotel
                    if default_hotel not in food_item.hotels.all():
                        food_item.hotels.add(default_hotel)
                    
                    # Create order item with validated hotel
                    OrderItem.objects.create(
                        order=order,
                        food_item=food_item,
                        quantity=item_data["quantity"],
                        hotel=default_hotel
                    )
            
            # Send confirmation to vendor
            self.twilio_service.send_confirmation(
                clean_number,
                str(order.order_id),
                order_details
            )
            
            # Check if we should forward the order immediately or wait for batch processing
            # If the delivery date is today, send immediately; otherwise, it will be sent in batch
            today = timezone.now().date()
            
            if delivery_date == today and vendor.central_kitchen_number:
                # For same-day orders, forward immediately
                self.twilio_service.forward_to_central_kitchen(
                    vendor.central_kitchen_number,
                    vendor.name,
                    str(order.order_id),
                    order_details
                )
                logger.info(f"Same-day order {order.order_id} forwarded immediately to kitchen at {vendor.central_kitchen_number}")
                # Mark as sent so it's not included in the batch
                order.batch_sent = True
                order.save(update_fields=['batch_sent'])
            else:
                # If it's for a future date, inform the vendor it will be processed in batch
                if vendor.central_kitchen_number:
                    logger.info(f"Order {order.order_id} will be sent to kitchen in batch processing at 8PM")
                else:
                    logger.warning(f"No central kitchen number set for vendor {vendor.name}. Order not forwarded.")
            
            return order
            
        except Exception as e:
            logger.error(f"Error processing WhatsApp message: {str(e)}")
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
            
            # Send confirmation to customer if they have a WhatsApp-enabled number
            self.twilio_service.send_confirmation(
                customer_phone,
                str(order.order_id),
                order_details
            )
            
            # Forward to central kitchen if the vendor has one set up
            if vendor.central_kitchen_number:
                self.twilio_service.forward_to_central_kitchen(
                    vendor.central_kitchen_number,
                    vendor.name,
                    str(order.order_id),
                    order_details
                )
                logger.info(f"Web order {order.order_id} forwarded to central kitchen at {vendor.central_kitchen_number}")
            
            return True, order, None
            
        except Exception as e:
            logger.error(f"Error placing web order: {str(e)}")
            return False, None, str(e)