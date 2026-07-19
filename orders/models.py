from django.conf import settings
from django.db import models

from menus.models import MenuItem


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


class MealWindow(models.Model):
    """Per-building serving window for a meal, used by the "hasn't eaten"
    report to decide when a meal's cutoff has passed and which fulfilled
    orders count toward it. Buildings without rows fall back to the defaults
    in orders.reports.DEFAULT_MEAL_WINDOWS.
    """
    building = models.ForeignKey(
        'buildings.Building',
        on_delete=models.CASCADE,
        related_name='meal_windows',
    )
    meal_type = models.CharField(max_length=20, choices=MenuItem.MealType.choices)
    start_time = models.TimeField()
    end_time = models.TimeField()

    class Meta:
        unique_together = ['building', 'meal_type']
        ordering = ['start_time']

    def __str__(self):
        return f"{self.building.name} {self.get_meal_type_display()} ({self.start_time}–{self.end_time})"


class WellnessCheck(models.Model):
    """An auditable record that a staff member checked on a resident who missed
    a meal. Append-only: state is never edited in place — escalating or clearing
    a concern means logging another check. The latest check for a given
    (resident, date, meal) decides the resident's current status on the report.
    """
    class Outcome(models.TextChoices):
        OK = 'ok', 'OK'
        FOLLOW_UP = 'follow_up', 'Needs follow-up'

    resident = models.ForeignKey(
        'Resident.Resident',
        on_delete=models.CASCADE,
        related_name='wellness_checks',
    )
    building = models.ForeignKey(
        'buildings.Building',
        on_delete=models.CASCADE,
        related_name='wellness_checks',
    )
    date = models.DateField()
    meal_type = models.CharField(max_length=20, choices=MenuItem.MealType.choices)
    note = models.TextField()
    outcome = models.CharField(
        max_length=20,
        choices=Outcome.choices,
        default=Outcome.OK,
    )
    checked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='wellness_checks',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['building', 'date']),
            models.Index(fields=['resident', 'date']),
        ]

    def __str__(self):
        return f"Check on {self.resident} ({self.meal_type} {self.date}) - {self.get_outcome_display()}"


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
