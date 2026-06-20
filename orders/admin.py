from django.contrib import admin

from .models import DeliveryLocation, Notification, Order, OrderItem, OrderStatusChange


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


class OrderStatusChangeInline(admin.TabularInline):
    model = OrderStatusChange
    extra = 0
    readonly_fields = ('old_status', 'new_status', 'changed_by', 'changed_at')


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('pk', 'customer_name', 'delivery_location', 'total', 'status', 'building', 'created_by', 'created_at')
    list_filter = ('status', 'building')
    inlines = [OrderItemInline, OrderStatusChangeInline]


@admin.register(DeliveryLocation)
class DeliveryLocationAdmin(admin.ModelAdmin):
    list_display = ('name', 'building')
    list_filter = ('building',)


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'message', 'is_read', 'created_at')
    list_filter = ('is_read',)
