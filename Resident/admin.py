from django.contrib import admin

from .models import Resident


@admin.register(Resident)
class ResidentAdmin(admin.ModelAdmin):
    list_display = ('firstname', 'lastname', 'roomNum', 'building')
    list_filter = ('building',)

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        return qs.filter(building=request.user.building)

    def save_model(self, request, obj, form, change):
        if not obj.building_id and not request.user.is_superuser:
            obj.building = request.user.building
        super().save_model(request, obj, form, change)
