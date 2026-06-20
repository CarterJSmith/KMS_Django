from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from buildings.models import Building

from .forms import MenuForm, MenuItemForm
from .models import Menu, MenuItem


def _check_menu_access(request, building_slug):
    building = get_object_or_404(Building, slug=building_slug)
    if not request.user.can_access_building(building):
        raise Http404
    if not (request.user.is_superuser or request.user.groups.filter(name='manager').exists()):
        raise PermissionDenied
    return building


def menu_list(request, building_slug):
    building = _check_menu_access(request, building_slug)
    menus = Menu.objects.filter(building=building)
    static_menus = [m for m in menus if m.is_static]
    active_menus = [m for m in menus if not m.is_static and m.status == 'active']
    staged_menus = [m for m in menus if not m.is_static and m.status == 'staged']
    past_menus = [m for m in menus if not m.is_static and m.status == 'past']
    return render(request, 'menus/menu_list.html', {
        'building': building,
        'static_menus': static_menus,
        'active_menus': active_menus,
        'staged_menus': staged_menus,
        'past_menus': past_menus,
    })


def menu_create(request, building_slug):
    building = _check_menu_access(request, building_slug)
    if request.method == 'POST':
        form = MenuForm(request.POST)
        if form.is_valid():
            menu = form.save(commit=False)
            menu.building = building
            menu.created_by = request.user
            if menu.is_static:
                menu.start_date = None
                menu.end_date = None
            menu.save()
            return redirect('menu_detail', building_slug=building.slug, pk=menu.pk)
    else:
        form = MenuForm()
    return render(request, 'menus/menu_form.html', {
        'building': building,
        'form': form,
        'action': 'Create',
    })


def menu_edit(request, building_slug, pk):
    building = _check_menu_access(request, building_slug)
    menu = get_object_or_404(Menu, pk=pk, building=building)
    if request.method == 'POST':
        form = MenuForm(request.POST, instance=menu)
        if form.is_valid():
            menu = form.save(commit=False)
            if menu.is_static:
                menu.start_date = None
                menu.end_date = None
            menu.save()
            return redirect('menu_detail', building_slug=building.slug, pk=menu.pk)
    else:
        form = MenuForm(instance=menu)
    return render(request, 'menus/menu_form.html', {
        'building': building,
        'form': form,
        'menu': menu,
        'action': 'Edit',
    })


def menu_delete(request, building_slug, pk):
    building = _check_menu_access(request, building_slug)
    menu = get_object_or_404(Menu, pk=pk, building=building)
    if request.method == 'POST':
        menu.delete()
        return redirect('menu_list', building_slug=building.slug)
    return render(request, 'menus/menu_confirm_delete.html', {
        'building': building,
        'menu': menu,
    })


def menu_detail(request, building_slug, pk):
    building = _check_menu_access(request, building_slug)
    menu = get_object_or_404(Menu, pk=pk, building=building)
    items = menu.items.all()
    if menu.is_static:
        grouped_items = {'Items': [i for i in items]}
    else:
        grouped_items = {
            'Breakfast': [i for i in items if i.meal_type == MenuItem.MealType.BREAKFAST],
            'Lunch': [i for i in items if i.meal_type == MenuItem.MealType.LUNCH],
            'Dinner': [i for i in items if i.meal_type == MenuItem.MealType.DINNER],
        }
    return render(request, 'menus/menu_detail.html', {
        'building': building,
        'menu': menu,
        'grouped_items': grouped_items,
    })


def menu_item_add(request, building_slug, menu_pk):
    building = _check_menu_access(request, building_slug)
    menu = get_object_or_404(Menu, pk=menu_pk, building=building)
    if request.method == 'POST':
        form = MenuItemForm(request.POST)
        if form.is_valid():
            item = form.save(commit=False)
            item.menu = menu
            if menu.is_static:
                item.meal_type = None
            item.save()
            return redirect('menu_detail', building_slug=building.slug, pk=menu.pk)
    else:
        form = MenuItemForm()
    if menu.is_static:
        form.fields.pop('meal_type')
    return render(request, 'menus/menu_item_form.html', {
        'building': building,
        'menu': menu,
        'form': form,
        'action': 'Add',
    })


def menu_item_edit(request, building_slug, menu_pk, pk):
    building = _check_menu_access(request, building_slug)
    menu = get_object_or_404(Menu, pk=menu_pk, building=building)
    item = get_object_or_404(MenuItem, pk=pk, menu=menu)
    if request.method == 'POST':
        form = MenuItemForm(request.POST, instance=item)
        if form.is_valid():
            item = form.save(commit=False)
            if menu.is_static:
                item.meal_type = None
            item.save()
            return redirect('menu_detail', building_slug=building.slug, pk=menu.pk)
    else:
        form = MenuItemForm(instance=item)
    if menu.is_static:
        form.fields.pop('meal_type')
    return render(request, 'menus/menu_item_form.html', {
        'building': building,
        'menu': menu,
        'form': form,
        'item': item,
        'action': 'Edit',
    })


def menu_item_delete(request, building_slug, menu_pk, pk):
    building = _check_menu_access(request, building_slug)
    menu = get_object_or_404(Menu, pk=menu_pk, building=building)
    item = get_object_or_404(MenuItem, pk=pk, menu=menu)
    if request.method == 'POST':
        item.delete()
        return redirect('menu_detail', building_slug=building.slug, pk=menu.pk)
    return render(request, 'menus/menu_item_confirm_delete.html', {
        'building': building,
        'menu': menu,
        'item': item,
    })
