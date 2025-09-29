from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.http import HttpResponse
from django.conf import settings
import logging

logger = logging.getLogger(__name__)

@csrf_exempt
@require_POST
def twilio_webhook(request):
    """
    Webhook endpoint for Twilio to post WhatsApp messages
    """
    try:
        # Extract the message and number from Twilio request
        from_number = request.POST.get('From', '')
        message_body = request.POST.get('Body', '')
        
        # Log the received data for debugging
        logger.info(f"Received WhatsApp message - From: {from_number}, Body: {message_body}")
        
        if not from_number or not message_body:
            logger.error("Missing parameters in Twilio webhook")
            return HttpResponse("Missing parameters", status=400)
        
        # Clean the phone number (remove 'whatsapp:' prefix if present)
        if from_number.startswith('whatsapp:'):
            from_number = from_number[9:]  # Remove 'whatsapp:' prefix
        
        # Import here to avoid circular imports
        from .services.order_service import OrderService
        order_service = OrderService()
        
        # Process the incoming message
        order = order_service.process_whatsapp_message(from_number, message_body)
        
        if order:
            logger.info(f"Order created successfully: {order.order_id}")
            # Return a TwiML response to send a confirmation message
            from twilio.twiml.messaging_response import MessagingResponse
            response = MessagingResponse()
            response.message(f"✅ Order received! Order ID: {order.order_id}")
            return HttpResponse(str(response), content_type='text/xml')
        else:
            logger.error("Failed to create order")
            # Return a TwiML response for errors
            from twilio.twiml.messaging_response import MessagingResponse
            response = MessagingResponse()
            response.message("❌ Sorry, we couldn't process your order. Please check your message format or contact support.")
            return HttpResponse(str(response), content_type='text/xml')
            
    except Exception as e:
        logger.error(f"Error in twilio webhook: {str(e)}")
        return HttpResponse("Server error", status=500)