from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.text import slugify


class Building(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    address = models.CharField(max_length=255, blank=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class User(AbstractUser):
    building = models.ForeignKey(
        Building,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='users',
    )

    @property
    def is_building_admin(self):
        return self.is_superuser or self.is_staff

    def can_access_building(self, building):
        if self.is_superuser:
            return True
        return self.building == building
