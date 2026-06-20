from django.contrib import admin

from .models import Menu, MenuItem


class MenuItemInline(admin.TabularInline):
    model = MenuItem
    extra = 1


@admin.register(Menu)
class MenuAdmin(admin.ModelAdmin):
    list_display = ('name', 'building', 'is_static', 'start_date', 'end_date', 'status')
    list_filter = ('building', 'is_static')
    inlines = [MenuItemInline]
