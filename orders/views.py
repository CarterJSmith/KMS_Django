from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.utils import timezone

from buildings.models import Building
from menus.models import Menu, MenuItem
from Resident.models import Resident

from .forms import DeliveryLocationForm, MealWindowsForm, WellnessCheckForm
from .models import (
    DeliveryLocation,
    MealWindow,
    Notification,
    Order,
    OrderItem,
    OrderStatusChange,
    WellnessCheck,
)
from .reports import MEAL_ORDER, get_meal_windows, unfed_report


def _get_building_or_404(request, building_slug):
    building = get_object_or_404(Building, slug=building_slug)
    if not request.user.can_access_building(building):
        raise Http404
    return building


def _check_cook_or_manager(request, building_slug):
    building = _get_building_or_404(request, building_slug)
    if not request.user.has_cook_powers(building):
        raise PermissionDenied
    return building


def _check_manager(request, building_slug):
    building = _get_building_or_404(request, building_slug)
    if not request.user.has_manager_powers(building):
        raise PermissionDenied
    return building


# --- Order placement ---

MEAL_ORDER = ['breakfast', 'lunch', 'dinner']


def _group_menu_items(menu, selected=None):
    """Group items by meal type in breakfast, lunch, dinner order.

    `selected` maps a MenuItem pk to {'qty', 'notes'} so the form can be
    pre-filled when editing an order; items absent from it default to
    unselected with quantity 1 and no note.
    """
    selected = selected or {}
    items = list(menu.items.all())
    for item in items:
        sel = selected.get(item.pk)
        item.is_selected = sel is not None
        item.sel_qty = sel['qty'] if sel else 1
        item.sel_note = sel['notes'] if sel else ''
    if menu.is_static:
        return [{'label': None, 'items': items}]
    groups = []
    for meal in MEAL_ORDER:
        label = dict(MenuItem.MealType.choices).get(meal, meal.title())
        meal_items = [i for i in items if i.meal_type == meal]
        if meal_items:
            groups.append({'label': label, 'items': meal_items})
    return groups


def _build_menu_data(building, selected=None):
    menus = Menu.objects.filter(building=building).prefetch_related('items')
    active_menus = [m for m in menus if m.status == 'active']
    return [{'menu': m, 'groups': _group_menu_items(m, selected)} for m in active_menus]


def _selected_from_order(order):
    """The order's current line items keyed by menu item pk, for the edit form."""
    return {
        li.menu_item_id: {'qty': li.quantity, 'notes': li.notes}
        for li in order.line_items.all()
        if li.menu_item_id
    }


def _selected_from_post(request):
    """Rebuild the selection from POST so a validation error keeps the form state."""
    selected = {}
    for item_id in request.POST.getlist('items'):
        try:
            pk = int(item_id)
            qty = max(1, int(request.POST.get(f'qty_{item_id}', '1')))
        except (ValueError, TypeError):
            continue
        selected[pk] = {'qty': qty, 'notes': request.POST.get(f'note_{item_id}', '').strip()}
    return selected


def _populate_order_from_post(request, building, order):
    """Apply POSTed customer/items/notes to `order`. Returns (order, error).

    Shared by place_order (a fresh order) and order_edit (an existing pending
    order). On the "no items" error nothing is written, so callers can safely
    re-render with the untouched order.
    """
    resident_id = request.POST.get('resident')
    customer_name = request.POST.get('customer_name', '').strip()
    location_id = request.POST.get('delivery_location')
    order_notes = request.POST.get('notes', '').strip()

    resident = None
    if resident_id:
        resident = Resident.objects.filter(pk=resident_id, building=building).first()
        if resident:
            customer_name = f"{resident.firstname} {resident.lastname}"
    if not customer_name:
        customer_name = request.user.get_full_name() or request.user.username

    location = None
    if location_id:
        location = DeliveryLocation.objects.filter(pk=location_id, building=building).first()

    quantities = {}
    item_notes = {}
    for item_id in request.POST.getlist('items'):
        try:
            quantities[int(item_id)] = max(1, int(request.POST.get(f'qty_{item_id}', '1')))
        except (ValueError, TypeError):
            quantities[int(item_id)] = 1
        note = request.POST.get(f'note_{item_id}', '').strip()
        if note:
            item_notes[int(item_id)] = note

    if not quantities:
        return None, 'Please select at least one item.'

    order.resident = resident
    order.customer_name = customer_name
    order.delivery_location = location
    order.notes = order_notes
    order.save()

    # Rebuild the line items from scratch (simplest correct edit strategy).
    order.line_items.all().delete()
    total = Decimal('0')
    created = []
    for mi in MenuItem.objects.filter(pk__in=quantities.keys()):
        qty = quantities[mi.pk]
        created.append(OrderItem.objects.create(
            order=order,
            menu_item=mi,
            menu_item_name=mi.name,
            price=mi.price,
            quantity=qty,
            notes=item_notes.get(mi.pk, ''),
        ))
        total += mi.price * qty
    # Build the snapshot from what we just wrote — the prefetch cache on `order`
    # is stale after the delete/recreate, so don't use items_display here.
    order.items_text = ', '.join(f'{li.quantity}x {li.menu_item_name}' for li in created)
    order.total = total
    order.save()
    return order, None


def place_order(request, building_slug):
    building = _get_building_or_404(request, building_slug)
    locations = DeliveryLocation.objects.filter(building=building)
    residents = Resident.objects.filter(building=building).order_by('lastname', 'firstname')

    if request.method == 'POST':
        order = Order(building=building, created_by=request.user, status=Order.Status.PENDING)
        _, error = _populate_order_from_post(request, building, order)
        if error:
            return TemplateResponse(request, 'orders/place_order.html', {
                'building': building,
                'menu_data': _build_menu_data(building, _selected_from_post(request)),
                'locations': locations,
                'residents': residents,
                'error': error,
                'order_notes': request.POST.get('notes', '').strip(),
            })
        return redirect('my_orders', building_slug=building.slug)

    return TemplateResponse(request, 'orders/place_order.html', {
        'building': building,
        'menu_data': _build_menu_data(building),
        'locations': locations,
        'residents': residents,
    })


def order_edit(request, building_slug, pk):
    building = _get_building_or_404(request, building_slug)
    order = get_object_or_404(
        Order.objects.select_related('resident', 'delivery_location').prefetch_related('line_items'),
        pk=pk, building=building,
    )
    # The person who placed the order, or anyone with cook/manager powers, may edit.
    if not (request.user == order.created_by or request.user.has_cook_powers(building)):
        raise PermissionDenied
    # Editing is only allowed until the kitchen accepts the order.
    if order.status != Order.Status.PENDING:
        raise PermissionDenied

    locations = DeliveryLocation.objects.filter(building=building)
    residents = Resident.objects.filter(building=building).order_by('lastname', 'firstname')
    return_url = 'order_list' if request.user.has_cook_powers(building) else 'my_orders'
    edit_context = {
        'building': building,
        'locations': locations,
        'residents': residents,
        'order': order,
        'page_title': f'Edit Order #{order.pk}',
        'submit_label': 'Save Changes',
        'cancel_url': return_url,
    }

    if request.method == 'POST':
        _, error = _populate_order_from_post(request, building, order)
        if error:
            return TemplateResponse(request, 'orders/place_order.html', {
                **edit_context,
                'menu_data': _build_menu_data(building, _selected_from_post(request)),
                'error': error,
                'order_notes': request.POST.get('notes', '').strip(),
            })
        return redirect(return_url, building_slug=building.slug)

    return TemplateResponse(request, 'orders/place_order.html', {
        **edit_context,
        'menu_data': _build_menu_data(building, _selected_from_order(order)),
        'order_notes': order.notes,
    })


# --- Order board (cook/manager — no Fulfill button here) ---

def order_board(request, building_slug):
    building = _check_cook_or_manager(request, building_slug)
    active_statuses = [
        Order.Status.PENDING,
        Order.Status.PREPARING,
        Order.Status.READY,
    ]
    orders = Order.objects.filter(
        building=building, status__in=active_statuses,
    ).select_related('delivery_location', 'created_by').prefetch_related('line_items')
    columns = []
    for status_value, status_label in Order.Status.choices:
        if status_value in active_statuses:
            columns.append({
                'status': status_value,
                'label': status_label,
                'orders': [o for o in orders if o.status == status_value],
            })
    return TemplateResponse(request, 'orders/order_board.html', {
        'building': building,
        'columns': columns,
    })


def order_update_status(request, building_slug, pk):
    building = _check_cook_or_manager(request, building_slug)
    order = get_object_or_404(Order, pk=pk, building=building)
    if request.method == 'POST':
        new_status = request.POST.get('status')
        valid = [s[0] for s in Order.Status.choices]
        if new_status in valid and new_status != order.status:
            old_status = order.status
            OrderStatusChange.objects.create(
                order=order,
                old_status=old_status,
                new_status=new_status,
                changed_by=request.user,
            )
            order.status = new_status
            order.save()
            if new_status == Order.Status.READY and order.created_by:
                Notification.objects.create(
                    user=order.created_by,
                    order=order,
                    message=f'Order #{order.pk} is ready! ({order.items_display})',
                )
    return redirect('order_board', building_slug=building.slug)


# --- Delivery queue (employees deliver and mark fulfilled) ---

def delivery_queue(request, building_slug):
    building = _get_building_or_404(request, building_slug)
    Notification.objects.filter(
        user=request.user, order__building=building, is_read=False,
    ).update(is_read=True)
    ready_orders = Order.objects.filter(
        building=building, status=Order.Status.READY,
    ).select_related('delivery_location', 'created_by')
    return TemplateResponse(request, 'orders/delivery_queue.html', {
        'building': building,
        'orders': ready_orders,
    })


def order_mark_delivered(request, building_slug, pk):
    building = _get_building_or_404(request, building_slug)
    order = get_object_or_404(Order, pk=pk, building=building, status=Order.Status.READY)
    if request.method == 'POST':
        OrderStatusChange.objects.create(
            order=order,
            old_status=order.status,
            new_status=Order.Status.FULFILLED,
            changed_by=request.user,
        )
        order.status = Order.Status.FULFILLED
        order.save()
    return redirect('delivery_queue', building_slug=building.slug)


# --- Order lists ---

def order_list(request, building_slug):
    building = _check_cook_or_manager(request, building_slug)

    # Date window: today (default), last 7 days, or all time.
    # localdate() keeps "today" in the building's timezone, not UTC.
    date_range = request.GET.get('range', 'today')
    if date_range not in ('today', '7days', 'alltime'):
        date_range = 'today'
    today = timezone.localdate()

    orders = (
        Order.objects
        .filter(building=building)
        .select_related('delivery_location', 'created_by', 'resident')
        .prefetch_related('line_items')  # avoids an N+1 from items_display
    )
    if date_range == 'today':
        # Calendar "today" in the building's timezone.
        orders = orders.filter(created_at__date=today)
    elif date_range == '7days':
        # Rolling 168-hour window, so it matches the displayed age ("6 days
        # 21 hours ago" is < 7 days and must show). A calendar-date window
        # would drop orders that are under 7 days old but land on the 8th date.
        orders = orders.filter(created_at__gte=timezone.now() - timedelta(days=7))
    # 'alltime' applies no date filter.

    # One search box: customer/resident name or order number. Matching is
    # partial and case-insensitive (icontains). A multi-word query matches each
    # word separately, so "carter smith" finds a resident whose first and last
    # names live in different columns.
    q = request.GET.get('q', '').strip()
    if q:
        for term in q.split():
            term_q = (
                Q(customer_name__icontains=term)
                | Q(resident__firstname__icontains=term)
                | Q(resident__lastname__icontains=term)
            )
            if term.isdigit() and len(term) <= 9:
                term_q |= Q(pk=int(term))
            orders = orders.filter(term_q)

    paginator = Paginator(orders, 25)
    page_obj = paginator.get_page(request.GET.get('page'))

    return TemplateResponse(request, 'orders/order_list.html', {
        'building': building,
        'orders': page_obj,
        'page_obj': page_obj,
        'range': date_range,
        'q': q,
        'today': today,
        'total_count': paginator.count,
        'is_manager': request.user.has_manager_powers(building),  # gates the Audit link
    })


def my_orders(request, building_slug):
    building = _get_building_or_404(request, building_slug)
    orders = Order.objects.filter(building=building, created_by=request.user).select_related('delivery_location')
    return TemplateResponse(request, 'orders/my_orders.html', {
        'building': building,
        'orders': orders,
    })


# --- Audit log (manager/superuser) ---

def order_audit_log(request, building_slug, pk):
    building = _check_manager(request, building_slug)
    order = get_object_or_404(
        Order.objects.select_related('delivery_location', 'created_by', 'resident')
        .prefetch_related('line_items'),
        pk=pk, building=building,
    )
    changes = order.status_changes.select_related('changed_by').all()
    return TemplateResponse(request, 'orders/order_audit_log.html', {
        'building': building,
        'order': order,
        'changes': changes,
    })


# --- Notifications ---

def notifications(request, building_slug):
    building = _get_building_or_404(request, building_slug)
    user_notifications = Notification.objects.filter(user=request.user, order__building=building)
    return TemplateResponse(request, 'orders/notifications.html', {
        'building': building,
        'notifications': user_notifications,
    })


def notification_mark_read(request, building_slug, pk):
    _get_building_or_404(request, building_slug)
    notification = get_object_or_404(Notification, pk=pk, user=request.user)
    if request.method == 'POST':
        notification.is_read = True
        notification.save()
    return redirect('notifications', building_slug=building_slug)


def notifications_mark_all_read(request, building_slug):
    building = _get_building_or_404(request, building_slug)
    if request.method == 'POST':
        Notification.objects.filter(user=request.user, order__building=building, is_read=False).update(is_read=True)
    return redirect('notifications', building_slug=building_slug)


def notification_count_json(request, building_slug):
    """Fallback polling endpoint for notification count."""
    _get_building_or_404(request, building_slug)
    count = Notification.objects.filter(user=request.user, is_read=False).count()
    return JsonResponse({'count': count})


# --- Delivery locations (manager) ---

def delivery_location_list(request, building_slug):
    building = _check_manager(request, building_slug)
    locations = DeliveryLocation.objects.filter(building=building)
    return TemplateResponse(request, 'orders/delivery_locations.html', {
        'building': building,
        'locations': locations,
    })


def delivery_location_add(request, building_slug):
    building = _check_manager(request, building_slug)
    if request.method == 'POST':
        form = DeliveryLocationForm(request.POST)
        if form.is_valid():
            loc = form.save(commit=False)
            loc.building = building
            loc.save()
            return redirect('delivery_location_list', building_slug=building.slug)
    else:
        form = DeliveryLocationForm()
    return TemplateResponse(request, 'orders/delivery_location_form.html', {
        'building': building,
        'form': form,
        'action': 'Add',
    })


def delivery_location_delete(request, building_slug, pk):
    building = _check_manager(request, building_slug)
    location = get_object_or_404(DeliveryLocation, pk=pk, building=building)
    if request.method == 'POST':
        location.delete()
        return redirect('delivery_location_list', building_slug=building.slug)
    return TemplateResponse(request, 'orders/delivery_location_confirm_delete.html', {
        'building': building,
        'location': location,
    })


# --- Reports (manager) ---

def reports(request, building_slug):
    """Reports home. For now, the "hasn't eaten" tracker; more to come."""
    building = _check_manager(request, building_slug)
    report = unfed_report(building)
    return TemplateResponse(request, 'orders/reports.html', {
        'building': building,
        'report': report,
        'outcome_choices': WellnessCheck.Outcome.choices,
    })


def resident_check(request, building_slug, resident_pk):
    """Log an auditable wellness check on a resident who missed a meal."""
    building = _check_manager(request, building_slug)
    resident = get_object_or_404(Resident, pk=resident_pk, building=building)
    if request.method == 'POST':
        form = WellnessCheckForm(request.POST)
        if form.is_valid():
            WellnessCheck.objects.create(
                resident=resident,
                building=building,
                date=form.cleaned_data['date'],
                meal_type=form.cleaned_data['meal_type'],
                note=form.cleaned_data['note'],
                outcome=form.cleaned_data['outcome'],
                checked_by=request.user,
            )
            messages.success(
                request,
                f'Check logged for {resident.firstname} {resident.lastname}.',
            )
        else:
            # The form is inline on the report; surface the problem plainly.
            messages.error(request, 'A note is required to log a check.')
    return redirect('reports', building_slug=building.slug)


def check_log(request, building_slug):
    """Building-wide audit log of every wellness check."""
    building = _check_manager(request, building_slug)
    checks = (
        WellnessCheck.objects
        .filter(building=building)
        .select_related('resident', 'checked_by')
    )
    paginator = Paginator(checks, 25)
    page_obj = paginator.get_page(request.GET.get('page'))
    return TemplateResponse(request, 'orders/check_log.html', {
        'building': building,
        'checks': page_obj,
        'page_obj': page_obj,
        'total_count': paginator.count,
    })


def resident_check_history(request, building_slug, resident_pk):
    """Every wellness check logged for a single resident, newest first."""
    building = _check_manager(request, building_slug)
    resident = get_object_or_404(Resident, pk=resident_pk, building=building)
    checks = (
        resident.wellness_checks
        .select_related('checked_by')
        .all()
    )
    return TemplateResponse(request, 'orders/resident_check_history.html', {
        'building': building,
        'resident': resident,
        'checks': checks,
    })


def report_settings(request, building_slug):
    """Edit the building's meal serving windows used by the tracker."""
    building = _check_manager(request, building_slug)
    windows = {w['meal_type']: w for w in get_meal_windows(building)}

    if request.method == 'POST':
        form = MealWindowsForm(request.POST)
        if form.is_valid():
            for meal in MEAL_ORDER:
                MealWindow.objects.update_or_create(
                    building=building,
                    meal_type=meal,
                    defaults={
                        'start_time': form.cleaned_data[f'{meal}_start'],
                        'end_time': form.cleaned_data[f'{meal}_end'],
                    },
                )
            messages.success(request, 'Meal times updated.')
            return redirect('reports', building_slug=building.slug)
    else:
        initial = {}
        for meal in MEAL_ORDER:
            initial[f'{meal}_start'] = windows[meal]['start']
            initial[f'{meal}_end'] = windows[meal]['end']
        form = MealWindowsForm(initial=initial)

    meals = [
        {'label': windows[meal]['label'],
         'start': form[f'{meal}_start'],
         'end': form[f'{meal}_end']}
        for meal in MEAL_ORDER
    ]
    return TemplateResponse(request, 'orders/report_settings.html', {
        'building': building,
        'form': form,
        'meals': meals,
    })
