from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from buildings.models import Building

from .forms import ResidentForm
from .models import Resident


def _get_building_or_404(request, building_slug):
    building = get_object_or_404(Building, slug=building_slug)
    if not request.user.can_access_building(building):
        raise Http404
    return building


def resident_list(request, building_slug):
    building = _get_building_or_404(request, building_slug)
    residents = Resident.objects.filter(building=building)
    can_edit = request.user.has_perm('Resident.change_resident')
    can_add = request.user.has_perm('Resident.add_resident')
    can_delete = request.user.has_perm('Resident.delete_resident')
    return render(request, 'residents/resident_list.html', {
        'residents': residents,
        'building': building,
        'can_edit': can_edit,
        'can_add': can_add,
        'can_delete': can_delete,
    })


def resident_detail(request, building_slug, pk):
    building = _get_building_or_404(request, building_slug)
    resident = get_object_or_404(Resident, pk=pk, building=building)
    orders = resident.orders.select_related('delivery_location').all()
    can_edit = request.user.has_perm('Resident.change_resident')
    return render(request, 'residents/resident_detail.html', {
        'building': building,
        'resident': resident,
        'orders': orders,
        'can_edit': can_edit,
    })


def resident_edit(request, building_slug, pk):
    building = _get_building_or_404(request, building_slug)
    if not request.user.has_perm('Resident.change_resident'):
        raise PermissionDenied
    resident = get_object_or_404(Resident, pk=pk, building=building)
    if request.method == 'POST':
        form = ResidentForm(request.POST, instance=resident)
        if form.is_valid():
            form.save()
            return redirect('resident_list', building_slug=building.slug)
    else:
        form = ResidentForm(instance=resident)
    return render(request, 'residents/resident_form.html', {
        'form': form,
        'building': building,
        'resident': resident,
        'action': 'Edit',
    })


def resident_add(request, building_slug):
    building = _get_building_or_404(request, building_slug)
    if not request.user.has_perm('Resident.add_resident'):
        raise PermissionDenied
    if request.method == 'POST':
        form = ResidentForm(request.POST)
        if form.is_valid():
            resident = form.save(commit=False)
            resident.building = building
            resident.save()
            return redirect('resident_list', building_slug=building.slug)
    else:
        form = ResidentForm()
    return render(request, 'residents/resident_form.html', {
        'form': form,
        'building': building,
        'action': 'Add',
    })


def resident_delete(request, building_slug, pk):
    building = _get_building_or_404(request, building_slug)
    if not request.user.has_perm('Resident.delete_resident'):
        raise PermissionDenied
    resident = get_object_or_404(Resident, pk=pk, building=building)
    if request.method == 'POST':
        resident.delete()
        return redirect('resident_list', building_slug=building.slug)
    return render(request, 'residents/resident_confirm_delete.html', {
        'resident': resident,
        'building': building,
    })
