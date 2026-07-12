from django.conf import settings
from django.db import models


class DeliveryLocation(models.Model):
    building = models.ForeignKey(
        'buildings.Building',
        on_delete=models.CASCADE,
        related_name='delivery_locations',
    )
    name = models.CharField(max_length=100)

    class Meta:
        ordering = ['name']
        unique_together = ['building', 'name']

    def __str__(self):
        return self.name


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        CONFIRMED = 'confirmed', 'Confirmed'
        PREPARING = 'preparing', 'Preparing'
        READY = 'ready', 'Ready'
        FULFILLED = 'fulfilled', 'Fulfilled'
        CANCELLED = 'cancelled', 'Cancelled'

    building = models.ForeignKey(
        'buildings.Building',
        on_delete=models.CASCADE,
        related_name='orders',
    )
    resident = models.ForeignKey(
        'Resident.Resident',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='orders',
    )
    delivery_location = models.ForeignKey(
        DeliveryLocation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='orders',
    )
    customer_name = models.CharField(max_length=100)
    items_text = models.CharField(max_length=500, blank=True)
    notes = models.CharField(max_length=500, blank=True)
    total = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='orders_created',
    )

    class Meta:
        ordering = ['-created_at']
        indexes = [
            # Matches the All Orders filter (building) + default ordering.
            models.Index(fields=['building', '-created_at']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return f"Order #{self.pk} - {self.customer_name}"

    @property
    def items_display(self):
        line_items = self.line_items.all()
        if line_items:
            return ', '.join(f'{li.quantity}x {li.menu_item_name}' for li in line_items)
        return self.items_text


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='line_items',
    )
    menu_item = models.ForeignKey(
        'menus.MenuItem',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    menu_item_name = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=6, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)
    notes = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return f"{self.quantity}x {self.menu_item_name}"

    @property
    def subtotal(self):
        return self.price * self.quantity


class OrderStatusChange(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='status_changes',
    )
    old_status = models.CharField(max_length=20, choices=Order.Status.choices)
    new_status = models.CharField(max_length=20, choices=Order.Status.choices)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
    )
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['changed_at']

    def __str__(self):
        return f"Order #{self.order_id}: {self.old_status} -> {self.new_status}"


class Notification(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications',
    )
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='notifications',
    )
    message = models.CharField(max_length=255)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.message
