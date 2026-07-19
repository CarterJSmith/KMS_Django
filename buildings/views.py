from axes.models import AccessAttempt
from axes.utils import reset as axes_reset
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from orders.reports import unfed_report

from .forms import StaffAccountCreateForm, StaffPasswordResetForm
from .models import COOK_GROUP, EMPLOYEE_GROUP, Building, User

# Roles counted against the creation cap. Managers (created by admins) are a
# separate tier and are intentionally not capped here.
CAPPED_ROLES = [COOK_GROUP, EMPLOYEE_GROUP]


def home(request):
    user = request.user
    if user.is_superuser or user.is_support:
        return render(request, 'buildings/building_list.html', {
            'buildings': Building.objects.all(),
            'heading': 'All Buildings',
        })
    if user.is_regional_director:
        return render(request, 'buildings/building_list.html', {
            'buildings': user.managed_buildings.all(),
            'heading': 'Your Buildings',
        })
    if user.building:
        return redirect('building_dashboard', building_slug=user.building.slug)
    return render(request, 'buildings/no_building.html')


def building_dashboard(request, building_slug):
    building = get_object_or_404(Building, slug=building_slug)
    if not request.user.can_access_building(building):
        raise Http404
    user = request.user
    is_manager = user.has_manager_powers(building)
    return render(request, 'buildings/dashboard.html', {
        'building': building,
        'is_cook_or_manager': user.has_cook_powers(building),
        'is_manager': is_manager,
        'can_manage_accounts': user.can_manage_accounts(building),
        # Unresolved misses (never checked + needs-follow-up), for the Reports badge.
        'reports_unfed_count': unfed_report(building)['unresolved_count'] if is_manager else 0,
    })


# --- Staff-account management -----------------------------------------------

def _check_account_admin(request, building_slug):
    """Resolve the building and require account-management authority.

    Managers, regional directors, and the superuser qualify; support does not.
    """
    building = get_object_or_404(Building, slug=building_slug)
    if not request.user.can_access_building(building):
        raise Http404
    if not request.user.can_manage_accounts(building):
        raise PermissionDenied
    return building


def _get_managed_account(request, building, pk):
    """Fetch an account in this building that the requester is allowed to manage.

    Restricting to the requester's creatable roles stops a manager from touching
    other managers' or admins' accounts, while letting an admin manage managers.
    """
    account = get_object_or_404(User, pk=pk, building=building)
    if not account.groups.filter(name__in=request.user.creatable_account_roles()).exists():
        raise Http404
    return account


def _capped_account_count(building):
    """Active cook/employee accounts in this building that count against its cap.

    Each building has its own limit. Deactivated accounts do not consume a slot.
    """
    return User.objects.filter(
        building=building, groups__name__in=CAPPED_ROLES, is_active=True
    ).distinct().count()


def _locked_usernames():
    """Usernames currently locked out by django-axes."""
    return set(
        AccessAttempt.objects
        .filter(failures_since_start__gte=settings.AXES_FAILURE_LIMIT)
        .values_list('username', flat=True)
    )


def account_list(request, building_slug):
    building = _check_account_admin(request, building_slug)
    manageable_roles = request.user.creatable_account_roles()

    # Active is the default view; deactivated accounts live behind the toggle.
    status = request.GET.get('status', 'active')
    if status not in ('active', 'deactivated'):
        status = 'active'
    show_active = status == 'active'

    managed = User.objects.filter(building=building, groups__name__in=manageable_roles).distinct()
    accounts = managed.filter(is_active=show_active).order_by('username')

    locked = _locked_usernames()
    rows = [{
        'obj': account,
        'roles': list(account.groups.filter(name__in=manageable_roles).values_list('name', flat=True)),
        'is_locked': account.username in locked,
    } for account in accounts]

    limit = settings.MANAGER_CREATED_ACCOUNT_LIMIT
    used = _capped_account_count(building)
    limit_reached = used >= limit
    # Disable the create button only when the viewer can ONLY create capped roles
    # (a plain manager). Admins can still create managers when the cap is hit.
    only_capped = set(manageable_roles).issubset(set(CAPPED_ROLES))
    return render(request, 'buildings/account_list.html', {
        'building': building,
        'accounts': rows,
        'status': status,
        'show_active': show_active,
        'active_count': managed.filter(is_active=True).count(),
        'deactivated_count': managed.filter(is_active=False).count(),
        'limit': limit,
        'used': used,
        'remaining': max(limit - used, 0),
        'limit_reached': limit_reached,
        'create_disabled': limit_reached and only_capped,
    })


def account_create(request, building_slug):
    building = _check_account_admin(request, building_slug)
    allowed_roles = request.user.creatable_account_roles()
    limit = settings.MANAGER_CREATED_ACCOUNT_LIMIT

    if request.method == 'POST':
        form = StaffAccountCreateForm(request.POST, allowed_roles=allowed_roles)
        if form.is_valid():
            role = form.cleaned_data['role']
            # The cap only applies to cook/employee accounts, per building.
            if role in CAPPED_ROLES and _capped_account_count(building) >= limit:
                messages.error(request, f'Account limit reached ({limit}) for {building.name}. No more cook/employee accounts can be created here.')
                return redirect('account_list', building_slug=building.slug)
            account = form.save(commit=False)
            account.building = building
            account.save()
            account.groups.add(Group.objects.get(name=role))
            messages.success(request, f'Account "{account.username}" created.')
            return redirect('account_list', building_slug=building.slug)
    else:
        form = StaffAccountCreateForm(allowed_roles=allowed_roles)

    return render(request, 'buildings/account_form.html', {
        'building': building,
        'form': form,
    })


def account_reset_password(request, building_slug, pk):
    building = _check_account_admin(request, building_slug)
    account = _get_managed_account(request, building, pk)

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
    building = _check_account_admin(request, building_slug)
    account = _get_managed_account(request, building, pk)

    if request.method == 'POST':
        axes_reset(username=account.username)
        messages.success(request, f'Lock lifted for "{account.username}". They can sign in again.')

    return redirect('account_list', building_slug=building.slug)


def account_deactivate(request, building_slug, pk):
    """Soft-delete: block sign-in but keep the record (and all order/audit history).

    Permanent deletion is intentionally not offered here — it stays a superuser
    action in the Django admin, for genuine data-erasure requests.
    """
    building = _check_account_admin(request, building_slug)
    account = _get_managed_account(request, building, pk)

    if request.method == 'POST':
        if account.pk == request.user.pk:
            messages.error(request, 'You cannot deactivate your own account.')
        else:
            account.is_active = False
            account.save(update_fields=['is_active'])
            messages.success(request, f'Account "{account.username}" deactivated. They can no longer sign in.')

    return redirect('account_list', building_slug=building.slug)


def account_reactivate(request, building_slug, pk):
    building = _check_account_admin(request, building_slug)
    account = _get_managed_account(request, building, pk)

    if request.method == 'POST':
        limit = settings.MANAGER_CREATED_ACCOUNT_LIMIT
        is_capped_role = account.groups.filter(name__in=CAPPED_ROLES).exists()
        # Reactivating re-consumes a slot, so respect the per-building cap.
        if is_capped_role and _capped_account_count(building) >= limit:
            messages.error(request, f'Cannot reactivate: {building.name} is at the {limit}-account limit. Deactivate another account first.')
        else:
            account.is_active = True
            account.save(update_fields=['is_active'])
            messages.success(request, f'Account "{account.username}" reactivated.')

    return redirect(f"{reverse('account_list', args=[building.slug])}?status=deactivated")
