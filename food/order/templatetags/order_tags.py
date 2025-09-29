from django import template

register = template.Library()

@register.filter
def filter_unsent_orders(orders):
    """Filter orders that haven't been sent to the kitchen yet"""
    return [order for order in orders if not order.batch_sent]