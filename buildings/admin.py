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
    list_filter = ('building', 'groups', 'is_staff', 'is_superuser', 'is_active')
    # managed_buildings is a regional_director's coverage; shown as a dual-list
    # selector. This is where a superuser provisions a regional_director:
    # add them to the 'regional_director' group and pick their buildings.
    filter_horizontal = BaseUserAdmin.filter_horizontal + ('managed_buildings',)
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Building', {'fields': ('building', 'managed_buildings')}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('Building', {'fields': ('building',)}),
    )
