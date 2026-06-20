from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from .models import Building


def home(request):
    user = request.user
    if user.is_superuser:
        buildings = Building.objects.all()
        return render(request, 'buildings/building_list.html', {'buildings': buildings})
    if user.building:
        return redirect('building_dashboard', building_slug=user.building.slug)
    return render(request, 'buildings/no_building.html')


def building_dashboard(request, building_slug):
    building = get_object_or_404(Building, slug=building_slug)
    if not request.user.can_access_building(building):
        raise Http404
    user = request.user
    is_cook_or_manager = user.is_superuser or user.groups.filter(name__in=['cook', 'manager']).exists()
    is_manager = user.is_superuser or user.groups.filter(name='manager').exists()
    return render(request, 'buildings/dashboard.html', {
        'building': building,
        'is_cook_or_manager': is_cook_or_manager,
        'is_manager': is_manager,
    })
