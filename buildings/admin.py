from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Building, User


@admin.register(Building)
class BuildingAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'address')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('username', 'email', 'building', 'is_staff', 'is_superuser')
    list_filter = ('building', 'is_staff', 'is_superuser', 'is_active')
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Building', {'fields': ('building',)}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('Building', {'fields': ('building',)}),
    )
