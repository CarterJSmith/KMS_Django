from django.urls import path

from . import views

urlpatterns = [
    path('', views.order_list, name='order_list'),
    path('mine/', views.my_orders, name='my_orders'),
    path('place/', views.place_order, name='place_order'),
    path('<int:pk>/edit/', views.order_edit, name='order_edit'),
    path('board/', views.order_board, name='order_board'),
    path('delivery/', views.delivery_queue, name='delivery_queue'),
    path('notifications/', views.notifications, name='notifications'),
    path('notifications/read-all/', views.notifications_mark_all_read, name='notifications_mark_all_read'),
    path('notifications/<int:pk>/read/', views.notification_mark_read, name='notification_mark_read'),
    path('notifications/count/', views.notification_count_json, name='notification_count'),
    path('reports/', views.reports, name='reports'),
    path('reports/settings/', views.report_settings, name='report_settings'),
    path('reports/log/', views.check_log, name='check_log'),
    path('reports/check/<int:resident_pk>/', views.resident_check, name='resident_check'),
    path('reports/resident/<int:resident_pk>/history/', views.resident_check_history, name='resident_check_history'),
    path('locations/', views.delivery_location_list, name='delivery_location_list'),
    path('locations/add/', views.delivery_location_add, name='delivery_location_add'),
    path('locations/<int:pk>/delete/', views.delivery_location_delete, name='delivery_location_delete'),
    path('<int:pk>/status/', views.order_update_status, name='order_update_status'),
    path('<int:pk>/delivered/', views.order_mark_delivered, name='order_mark_delivered'),
    path('<int:pk>/audit/', views.order_audit_log, name='order_audit_log'),
]
