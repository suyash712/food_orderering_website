import os
from twilio.rest import Client
import logging
from django.conf import settings

logger = logging.getLogger(__name__)

class TwilioService:
    def __init__(self):
        # Initialize Twilio client
        account_sid = settings.TWILIO_ACCOUNT_SID
        auth_token = settings.TWILIO_AUTH_TOKEN
        self.client = Client(account_sid, auth_token)
        self.from_number = settings.TWILIO_PHONE_NUMBER
    
    def send_confirmation(self, to_number, order_id, order_details):
        """
        Send order confirmation to vendor
        
        Args:
            to_number (str): Vendor phone number
            order_id (str): Order ID
            order_details (dict): The extracted order details
        """
        try:
            # Prepend WhatsApp: if not already there
            if not to_number.startswith('whatsapp:'):
                to_number = f'whatsapp:{to_number}'
            
            # Build confirmation message
            message = f"✅ Order #{order_id} Confirmed!\n\n"
            message += f"Delivery Date: {order_details['delivery_date']}\n\n"
            message += "Items:\n"
            
            for item in order_details["items"]:
                message += f"- {item['quantity']} x {item['name']}\n"
            
            if order_details.get("special_instructions"):
                message += f"\nSpecial Instructions: {order_details['special_instructions']}"
            
            message += "\n\nThank you for your order! We'll notify you once it's being prepared."
            
            # Send the message
            self.client.messages.create(
                body=message,
                from_=f'whatsapp:{self.from_number}',
                to=to_number
            )
            
            logger.info(f"Confirmation sent to {to_number} for order {order_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error sending confirmation: {str(e)}")
            return False
    
    def forward_to_central_kitchen(self, kitchen_number, vendor_name, order_id, order_details):
        """
        Forward order to central kitchen
        
        Args:
            kitchen_number (str): Central kitchen phone number
            vendor_name (str): Name of the vendor
            order_id (str): Order ID
            order_details (dict): The extracted order details
        """
        try:
            # Prepend WhatsApp: if not already there
            if not kitchen_number.startswith('whatsapp:'):
                kitchen_number = f'whatsapp:{kitchen_number}'
            
            # Build kitchen notification message
            message = f"🆕 New Order #{order_id} from {vendor_name}\n\n"
            message += f"Delivery Date: {order_details['delivery_date']}\n\n"
            message += "Items:\n"
            
            for item in order_details["items"]:
                message += f"- {item['quantity']} x {item['name']}\n"
            
            if order_details.get("special_instructions"):
                message += f"\nSpecial Instructions: {order_details['special_instructions']}"
            
            # Send the message
            self.client.messages.create(
                body=message,
                from_=f'whatsapp:{self.from_number}',
                to=kitchen_number
            )
            
            logger.info(f"Order {order_id} forwarded to kitchen at {kitchen_number}")
            return True
            
        except Exception as e:
            logger.error(f"Error forwarding to kitchen: {str(e)}")
            return False
    
    def send_batch_order(self, kitchen_number, message, pdf_path=None):
        """
        Send a batch order with optional PDF attachment
        
        Args:
            kitchen_number (str): Kitchen phone number
            message (str): Message body
            pdf_path (str, optional): Path to PDF file
        """
        try:
            # Prepend WhatsApp: if not already there
            if not kitchen_number.startswith('whatsapp:'):
                kitchen_number = f'whatsapp:{kitchen_number}'
            
            # If there's a PDF, attach it
            media_url = None
            if pdf_path:
                # For Twilio to access the file, it needs to be publicly accessible 
                # via a URL. In production, you'd upload it to something like S3
                # and generate a public URL. For this example, we're assuming
                # you have a media URL for the file.
                
                # This is a placeholder - you'd need to implement actual file hosting
                base_url = settings.MEDIA_URL_BASE
                relative_path = pdf_path.replace(settings.MEDIA_ROOT, '').lstrip('/')
                media_url = f"{base_url}/{relative_path}"
            
            # Create parameters
            params = {
                'body': message,
                'from_': f'whatsapp:{self.from_number}',
                'to': kitchen_number
            }
            
            # Add media if available
            if media_url:
                params['media_url'] = [media_url]
            
            # Send the message
            self.client.messages.create(**params)
            
            logger.info(f"Batch order sent to kitchen at {kitchen_number}")
            return True
            
        except Exception as e:
            logger.error(f"Error sending batch order: {str(e)}")
            return False