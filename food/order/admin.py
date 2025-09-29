# order/admin.py
from django.contrib import admin
from .models import Vendor, Hotel, FoodItem, Order, OrderItem

class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 1

@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = ('name', 'phone_number', 'central_kitchen_number', 'created_at')
    search_fields = ('name', 'phone_number', 'central_kitchen_number')
    list_filter = ('created_at',)
    fieldsets = (
        (None, {
            'fields': ('name', 'phone_number')
        }),
        ('Contact Details', {
            'fields': ('email', 'address', 'central_kitchen_number')
        }),
    )
@admin.register(Hotel)
class HotelAdmin(admin.ModelAdmin):
    list_display = ('name', 'phone_number', 'created_at')
    search_fields = ('name', 'address', 'phone_number')

@admin.register(FoodItem)
class FoodItemAdmin(admin.ModelAdmin):
    list_display = ('name', 'created_at')
    search_fields = ('name', 'description')
    filter_horizontal = ('hotels',)

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('order_id', 'vendor', 'delivery_date', 'status', 'created_at')
    list_filter = ('status', 'delivery_date', 'created_at')
    search_fields = ('order_id', 'vendor__name', 'raw_message')
    readonly_fields = ('order_id', 'created_at', 'raw_message')
    inlines = [OrderItemInline]

@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ('order', 'food_item', 'quantity', 'hotel')
    list_filter = ('hotel', 'food_item')
    search_fields = ('order__order_id', 'food_item__name')