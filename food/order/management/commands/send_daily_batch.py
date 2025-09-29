# order/management/commands/send_daily_batch.py
from django.core.management.base import BaseCommand
from order.services.batch_order_service import BatchOrderService
import logging

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Sends a daily batch of orders to central kitchens'

    def handle(self, *args, **options):
        try:
            batch_service = BatchOrderService()
            result = batch_service.process_daily_batch()
            
            if result:
                self.stdout.write(self.style.SUCCESS('Successfully sent daily batch of orders to kitchens'))
            else:
                self.stdout.write(self.style.ERROR('Failed to send daily batch of orders'))
                
        except Exception as e:
            logger.error(f"Error in send_daily_batch command: {str(e)}")
            self.stdout.write(self.style.ERROR(f'Error: {str(e)}'))