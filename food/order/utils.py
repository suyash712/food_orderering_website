import re
from datetime import datetime, timedelta
import dateparser  # install with: pip install dateparser

def parse_vendor_message(message):
    # Example message: "Need 2 Idli plates tomorrow"

    quantity_match = re.search(r'\b\d+\b', message)
    quantity = int(quantity_match.group()) if quantity_match else 1

    # remove quantity and get item
    item = re.sub(r'\b\d+\b', '', message, count=1)
    item = item.replace('Need', '').replace('need', '').strip()

    # parse date
    if "tomorrow" in message.lower():
        date = datetime.now().date() + timedelta(days=1)
    else:
        parsed_date = dateparser.parse(message, settings={'PREFER_DATES_FROM': 'future'})
        date = parsed_date.date() if parsed_date else datetime.now().date()

    return item, quantity, date
