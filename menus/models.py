from datetime import date

from django.conf import settings
from django.db import models


class Menu(models.Model):
    building = models.ForeignKey(
        'buildings.Building',
        on_delete=models.CASCADE,
        related_name='menus',
    )
    name = models.CharField(max_length=100)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    is_static = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_static', '-start_date']

    def __str__(self):
        if self.is_static:
            return f"{self.name} (Always Available)"
        return f"{self.name} ({self.start_date} – {self.end_date})"

    @property
    def status(self):
        if self.is_static:
            return 'active'
        today = date.today()
        if self.start_date > today:
            return 'staged'
        if self.end_date < today:
            return 'past'
        return 'active'


class MenuItem(models.Model):
    class MealType(models.TextChoices):
        BREAKFAST = 'breakfast', 'Breakfast'
        LUNCH = 'lunch', 'Lunch'
        DINNER = 'dinner', 'Dinner'

    menu = models.ForeignKey(
        Menu,
        on_delete=models.CASCADE,
        related_name='items',
    )
    meal_type = models.CharField(
        max_length=20,
        choices=MealType.choices,
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=100)
    description = models.CharField(max_length=255, blank=True)
    price = models.DecimalField(max_digits=6, decimal_places=2, default=0)

    class Meta:
        ordering = ['meal_type', 'name']

    def __str__(self):
        return self.name
