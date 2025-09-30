from django.urls import path
from . import views

urlpatterns = [
      path('order_history/', views.order_history, name='dashboard'),
      path('', views.home),
    path('order/<uuid:order_id>/', views.order_detail, name='order_detail'),
    path('webhook/twilio/', views.twilio_webhook, name='twilio_webhook'),
    path('test-whatsapp/', views.test_whatsapp, name='test_whatsapp'),
    
    
    
    # New URL patterns for order placement
    path('place-order', views.place_order, name='place_order'),
    path('get-hotels-for-item/<int:item_id>/', views.get_hotels_for_item, name='get_hotels_for_item'),
    path('submit-order/', views.submit_order, name='submit_order'),


     path('vendors/', views.vendor_list, name='vendor_list'),  # Page with vendors + button
    path('add-vendor/', views.add_vendor, name='add_vendor'), 

     path('hotels/', views.hotel_list, name='hotel_list'),
    path('add-hotel/', views.add_hotel, name='add_hotel'),

    

      path('send-orders/<str:date>/', views.send_orders_to_kitchen, name='send_orders_to_kitchen'),
    path('download-pdf/<str:date>/', views.download_order_pdf, name='download_order_pdf'),
      path('get-hotels-for-item/<int:item_id>/', views.get_hotels_for_item, name='get_hotels_for_item'),

       path('dashboard/', views.analytics_dashboard, name='analytics_dashboard'),
       path('send-order/<uuid:order_id>/', views.send_single_order, name='send_single_order'),
]