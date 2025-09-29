import os
import logging
from datetime import datetime, timedelta
from django.utils import timezone
from django.db.models import Prefetch
from django.conf import settings
from django.core.files.storage import default_storage
from io import BytesIO
import json

# Import reporting libraries for PDF generation
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet

from ..models import Order, OrderItem, Vendor
from .twilio_service import TwilioService

logger = logging.getLogger(__name__)

class BatchOrderService:
    """Service for handling batch processing of orders to send to kitchen at specific times"""
    
    def __init__(self):
        self.twilio_service = TwilioService()
        # Create the batch_orders directory if it doesn't exist
        batch_orders_dir = os.path.join(settings.MEDIA_ROOT, 'batch_orders')
        os.makedirs(batch_orders_dir, exist_ok=True)
    
    def process_daily_batch(self):
        """
        Process the daily batch of orders scheduled to run at 8 PM
        This sends all orders for the next day to respective kitchens
        """
        try:
            # Get tomorrow's date
            tomorrow = timezone.now().date() + timedelta(days=1)
            logger.info(f"Processing batch orders for delivery date: {tomorrow}")
            
            # Get orders for tomorrow that haven't been batched yet
            orders = Order.objects.filter(
                delivery_date=tomorrow,
                batch_sent=False  # Assuming we're adding this field to Order model
            ).prefetch_related(
                'vendor',
                'items__food_item',
                'items__hotel'
            )
            
            if not orders.exists():
                logger.info(f"No orders found for delivery date: {tomorrow}")
                return True  # No orders to process is still a successful run
                
            # Group orders by kitchen
            kitchen_orders = self._group_orders_by_kitchen(orders)
            
            # Generate a single PDF with all orders
            pdf_buffer = self.generate_order_pdf(orders, tomorrow)
            
            # Save the PDF
            pdf_filename = f'orders_{tomorrow.strftime("%Y-%m-%d")}.pdf'
            pdf_path = f'batch_orders/{pdf_filename}'
            default_storage.save(pdf_path, pdf_buffer)
            
            # Send orders to each kitchen
            for kitchen_number, kitchen_data in kitchen_orders.items():
                # Check if the kitchen has a valid number
                if not kitchen_number:
                    logger.warning(f"No kitchen number for vendors: {', '.join([v for v in kitchen_data['vendors']])}")
                    continue
                
                # Send a WhatsApp message with the PDF link
                order_ids = kitchen_data['order_ids']
                vendors = kitchen_data['vendors']
                items_count = kitchen_data['items_count']
                
                message = f"🍽️ SCHEDULED BATCH ORDER SUMMARY FOR {tomorrow.strftime('%Y-%m-%d')}\n\n"
                message += f"Total orders: {len(order_ids)}\n"
                message += f"From vendors: {', '.join(vendors)}\n"
                message += f"Total items: {items_count}\n\n"
                message += "Please check the attached PDF for complete details."
                
                # Assuming we have a method to send a file via WhatsApp
                # If not, we'll need to provide a download link
                self.twilio_service.send_batch_order(
                    kitchen_number,
                    message,
                    default_storage.path(pdf_path)
                )
                logger.info(f"Sent batch order summary to kitchen: {kitchen_number}")
            
            # Mark all orders as batched
            orders.update(batch_sent=True)
            
            return True
            
        except Exception as e:
            logger.error(f"Error in process_daily_batch: {str(e)}")
            return False
    
    def send_manual_batch(self, delivery_date):
        """
        Manually send orders for a specific date
        
        Args:
            delivery_date: The date for which to send orders
            
        Returns:
            tuple: (success, message)
        """
        try:
            # Get orders for the specified date 
            orders = Order.objects.filter(
                delivery_date=delivery_date
            ).prefetch_related(
                'vendor',
                'items__food_item',
                'items__hotel'
            )
            
            if not orders.exists():
                return False, f"No orders found for delivery date: {delivery_date}"
                
            # Group orders by kitchen
            kitchen_orders = self._group_orders_by_kitchen(orders)
            
            # Generate a single PDF with all orders
            pdf_buffer = self.generate_order_pdf(orders, delivery_date)
            
            # Save the PDF
            pdf_filename = f'orders_{delivery_date.strftime("%Y-%m-%d")}.pdf'
            pdf_path = f'batch_orders/{pdf_filename}'
            default_storage.save(pdf_path, pdf_buffer)
            
            # Send orders to each kitchen
            for kitchen_number, kitchen_data in kitchen_orders.items():
                # Check if the kitchen has a valid number
                if not kitchen_number:
                    logger.warning(f"No kitchen number for vendors: {', '.join([v for v in kitchen_data['vendors']])}")
                    continue
                
                # Send a WhatsApp message with the PDF link
                order_ids = kitchen_data['order_ids']
                vendors = kitchen_data['vendors']
                items_count = kitchen_data['items_count']
                
                message = f"🍽️ MANUAL BATCH ORDER SUMMARY FOR {delivery_date.strftime('%Y-%m-%d')}\n\n"
                message += f"Total orders: {len(order_ids)}\n"
                message += f"From vendors: {', '.join(vendors)}\n"
                message += f"Total items: {items_count}\n\n"
                message += "Please check the attached PDF for complete details."
                
                # Assuming we have a method to send a file via WhatsApp
                self.twilio_service.send_batch_order(
                    kitchen_number,
                    message,
                    default_storage.path(pdf_path)
                )
                logger.info(f"Sent manual batch order summary to kitchen: {kitchen_number}")
            
            # Mark all orders as batched
            orders.update(batch_sent=True)
            
            return True, f"Successfully sent {orders.count()} orders to kitchens for {delivery_date}"
            
        except Exception as e:
            error_msg = f"Error in send_manual_batch: {str(e)}"
            logger.error(error_msg)
            return False, error_msg
    
    def _group_orders_by_kitchen(self, orders):
        """
        Group orders by kitchen number
        
        Args:
            orders: QuerySet of orders
            
        Returns:
            dict: Kitchen number -> orders mapping
        """
        kitchen_orders = {}
        
        for order in orders:
            kitchen_number = order.vendor.central_kitchen_number
            
            # Initialize kitchen data if not exists
            if kitchen_number not in kitchen_orders:
                kitchen_orders[kitchen_number] = {
                    'orders': [],
                    'order_ids': [],
                    'vendors': set(),
                    'items_count': 0
                }
            
            # Add order to kitchen
            kitchen_orders[kitchen_number]['orders'].append(order)
            kitchen_orders[kitchen_number]['order_ids'].append(str(order.order_id))
            kitchen_orders[kitchen_number]['vendors'].add(order.vendor.name)
            
            # Count items
            items_count = sum(item.quantity for item in order.items.all())
            kitchen_orders[kitchen_number]['items_count'] += items_count
        
        return kitchen_orders
    
    def generate_order_pdf(self, orders, delivery_date):
        """
        Generate a PDF with all orders for a specific date
        
        Args:
            orders: QuerySet of orders
            delivery_date: The delivery date
            
        Returns:
            BytesIO: PDF buffer
        """
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4)
        styles = getSampleStyleSheet()
        elements = []
        
        # Add title
        title_style = styles["Heading1"]
        title = Paragraph(f"Orders for {delivery_date.strftime('%Y-%m-%d')}", title_style)
        elements.append(title)
        elements.append(Spacer(1, 12))
        
        # Group orders by vendor
        vendors = {}
        for order in orders:
            vendor_name = order.vendor.name
            if vendor_name not in vendors:
                vendors[vendor_name] = []
            vendors[vendor_name].append(order)
        
        # Create a table for each vendor
        for vendor_name, vendor_orders in vendors.items():
            # Add vendor name
            vendor_style = styles["Heading2"]
            vendor_title = Paragraph(f"Vendor: {vendor_name}", vendor_style)
            elements.append(vendor_title)
            elements.append(Spacer(1, 8))
            
            # Create order tables
            for order in vendor_orders:
                # Order header
                order_header = [
                    [f"Order ID: #{order.order_id}", f"Status: {order.status}", f"Created: {order.created_at.strftime('%Y-%m-%d %H:%M')}"]
                ]
                order_header_table = Table(order_header, colWidths=[doc.width/3.0]*3)
                order_header_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.orange),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
                    ('TOPPADDING', (0, 0), (-1, 0), 6),
                ]))
                elements.append(order_header_table)
                elements.append(Spacer(1, 6))
                
                # Order items
                item_data = [['Item', 'Quantity', 'Hotel']]
                for item in order.items.all():
                    item_data.append([
                        item.food_item.name,
                        str(item.quantity),
                        item.hotel.name if item.hotel else 'N/A'
                    ])
                
                # Create the table
                items_table = Table(item_data, colWidths=[doc.width/2.0, doc.width/4.0, doc.width/4.0])
                items_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.orange),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('ALIGN', (1, 1), (1, -1), 'CENTER'),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ]))
                elements.append(items_table)
                elements.append(Spacer(1, 12))
            
            elements.append(Spacer(1, 16))
        
        # Build the PDF
        doc.build(elements)
        buffer.seek(0)
        return buffer