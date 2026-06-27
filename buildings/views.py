from axes.models import AccessAttempt
from axes.utils import reset as axes_reset
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from .forms import StaffAccountCreateForm, StaffPasswordResetForm
from .models import Building, User

# Roles a manager creates and manages. Keep in sync with buildings/forms.py.
MANAGER_ROLES = ['cook', 'employee']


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


# --- Manager staff-account management ---------------------------------------

def _check_manager_access(request, building_slug):
    """Resolve the building and require the requester be a manager (or superuser)."""
    building = get_object_or_404(Building, slug=building_slug)
    if not request.user.can_access_building(building):
        raise Http404
    if not (request.user.is_superuser or request.user.groups.filter(name='manager').exists()):
        raise PermissionDenied
    return building


def _get_managed_account(building, pk):
    """Fetch a cook/employee account in this building, or 404.

    Restricting to MANAGER_ROLES stops a manager from resetting/unlocking other
    managers' or superusers' accounts.
    """
    account = get_object_or_404(User, pk=pk, building=building)
    if not account.groups.filter(name__in=MANAGER_ROLES).exists():
        raise Http404
    return account


def _staff_account_count():
    """Total cook/employee accounts that count against the creation cap.

    Counted across all buildings to honour a single "total accounts" limit.
    To make the cap per-building instead, add `.filter(building=building)`.
    """
    return User.objects.filter(groups__name__in=MANAGER_ROLES).distinct().count()


def _locked_usernames():
    """Usernames currently locked out by django-axes."""
    return set(
        AccessAttempt.objects
        .filter(failures_since_start__gte=settings.AXES_FAILURE_LIMIT)
        .values_list('username', flat=True)
    )


def account_list(request, building_slug):
    building = _check_manager_access(request, building_slug)
    accounts = (
        User.objects
        .filter(building=building, groups__name__in=MANAGER_ROLES)
        .distinct()
        .order_by('username')
    )
    locked = _locked_usernames()
    rows = [{
        'obj': account,
        'roles': list(account.groups.filter(name__in=MANAGER_ROLES).values_list('name', flat=True)),
        'is_locked': account.username in locked,
    } for account in accounts]

    limit = settings.MANAGER_CREATED_ACCOUNT_LIMIT
    used = _staff_account_count()
    return render(request, 'buildings/account_list.html', {
        'building': building,
        'accounts': rows,
        'limit': limit,
        'used': used,
        'remaining': max(limit - used, 0),
        'limit_reached': used >= limit,
    })


def account_create(request, building_slug):
    building = _check_manager_access(request, building_slug)
    limit = settings.MANAGER_CREATED_ACCOUNT_LIMIT

    if _staff_account_count() >= limit:
        messages.error(request, f'Account limit reached ({limit}). No more accounts can be created.')
        return redirect('account_list', building_slug=building.slug)

    if request.method == 'POST':
        form = StaffAccountCreateForm(request.POST)
        if form.is_valid():
            # Re-check at save time so two managers can't both slip past the cap.
            if _staff_account_count() >= limit:
                messages.error(request, f'Account limit reached ({limit}). No more accounts can be created.')
                return redirect('account_list', building_slug=building.slug)
            account = form.save(commit=False)
            account.building = building
            account.save()
            account.groups.add(Group.objects.get(name=form.cleaned_data['role']))
            messages.success(request, f'Account "{account.username}" created.')
            return redirect('account_list', building_slug=building.slug)
    else:
        form = StaffAccountCreateForm()

    return render(request, 'buildings/account_form.html', {
        'building': building,
        'form': form,
    })


def account_reset_password(request, building_slug, pk):
    building = _check_manager_access(request, building_slug)
    account = _get_managed_account(building, pk)

    if request.method == 'POST':
        form = StaffPasswordResetForm(account, request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, f'Password reset for "{account.username}".')
            return redirect('account_list', building_slug=building.slug)
    else:
        form = StaffPasswordResetForm(account)

    return render(request, 'buildings/account_password_form.html', {
        'building': building,
        'form': form,
        'account': account,
    })


def account_unlock(request, building_slug, pk):
    building = _check_manager_access(request, building_slug)
    account = _get_managed_account(building, pk)

    if request.method == 'POST':
        axes_reset(username=account.username)
        messages.success(request, f'Lock lifted for "{account.username}". They can sign in again.')

    return redirect('account_list', building_slug=building.slug)
