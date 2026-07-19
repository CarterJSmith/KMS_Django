"""The "resident hasn't eaten" tracker.

All of the domain logic lives here as plain functions with no HTTP or template
dependencies, so the same code powers the Reports page, the dashboard badge,
and (later) a scheduled command that turns un-fed residents into real
notifications.

"Eaten" is inferred from orders: a resident counts as fed for a meal today if
they have a FULFILLED order that covers that meal. A meal is only evaluated
once its serving window has closed — there is no point flagging a missed dinner
at breakfast time.
"""
from collections import defaultdict
from datetime import time

from django.utils import timezone

from Resident.models import Resident

from .models import Order, WellnessCheck

# Serving windows used when a building has not configured its own. Editable per
# building via the Report Settings page; these are just the starting point.
DEFAULT_MEAL_WINDOWS = {
    'breakfast': (time(5, 0), time(10, 30)),
    'lunch': (time(10, 30), time(14, 30)),
    'dinner': (time(14, 30), time(20, 0)),
}

# Canonical order and labels for the three meals.
MEAL_ORDER = ['breakfast', 'lunch', 'dinner']
MEAL_LABELS = {'breakfast': 'Breakfast', 'lunch': 'Lunch', 'dinner': 'Dinner'}


def get_meal_windows(building):
    """The building's serving windows, oldest first.

    Returns a list of dicts ({meal_type, label, start, end}), one per meal,
    filling in DEFAULT_MEAL_WINDOWS for any meal the building hasn't set.
    """
    configured = {
        mw.meal_type: (mw.start_time, mw.end_time)
        for mw in building.meal_windows.all()
    }
    windows = []
    for meal in MEAL_ORDER:
        start, end = configured.get(meal, DEFAULT_MEAL_WINDOWS[meal])
        windows.append({
            'meal_type': meal,
            'label': MEAL_LABELS[meal],
            'start': start,
            'end': end,
        })
    return windows


def meals_covered(order, windows):
    """Which meals a fulfilled order satisfies.

    Preference is the meal_type of the order's line items. When none carry a
    meal_type (e.g. items from a static menu, or items whose menu_item link was
    cleared), fall back to the serving window the order was created in.
    """
    covered = set()
    for li in order.line_items.all():
        mi = li.menu_item
        if mi and mi.meal_type:
            covered.add(mi.meal_type)
    if not covered:
        placed = timezone.localtime(order.created_at).time()
        for w in windows:
            if w['start'] <= placed < w['end']:
                covered.add(w['meal_type'])
                break
    return covered


def latest_checks(building, on_date):
    """Map (resident_id, meal_type) -> the most recent WellnessCheck that day.

    WellnessCheck's default ordering is newest-first, so the first row seen for
    each key is the current one.
    """
    latest = {}
    checks = (
        WellnessCheck.objects
        .filter(building=building, date=on_date)
        .select_related('checked_by')
    )
    for check in checks:
        key = (check.resident_id, check.meal_type)
        if key not in latest:
            latest[key] = check
    return latest


def _miss_state(check):
    """Current state of a missed meal given its latest check (or None).

    'ok' is resolved; 'unchecked' and 'follow_up' are unresolved and keep the
    resident on the dashboard badge.
    """
    if check is None:
        return 'unchecked'
    if check.outcome == WellnessCheck.Outcome.OK:
        return 'ok'
    return 'follow_up'


def unfed_report(building, now=None):
    """Residents who have not eaten, grouped by meal, annotated with check state.

    Only meals whose window has already closed are evaluated. Returns a dict the
    Reports template and the dashboard badge both read:
      - groups: [{meal_type, label, start, end, entries, total, fed_count,
                  unchecked, follow_up, ok, unresolved}]
        where each entry is {resident, check, state} and state is one of
        'unchecked' | 'follow_up' | 'ok'.
      - unfed_count: total (resident, meal) misses across closed meals
      - unresolved_count: misses still needing attention (unchecked + follow_up);
        this is what the dashboard badge shows.
      - checked_count: misses with any check logged
      - upcoming, resident_total, evaluated_at
    """
    now = now or timezone.localtime()
    today = now.date()
    current_time = now.time()
    windows = get_meal_windows(building)
    closed_windows = [w for w in windows if current_time >= w['end']]

    residents = list(
        Resident.objects.filter(building=building).order_by('lastname', 'firstname')
    )

    # resident_id -> set of meals they've been fed today.
    fed = defaultdict(set)
    checks = {}
    if closed_windows and residents:
        orders = (
            Order.objects
            .filter(
                building=building,
                status=Order.Status.FULFILLED,
                created_at__date=today,
                resident__isnull=False,
            )
            .prefetch_related('line_items__menu_item')
        )
        for order in orders:
            fed[order.resident_id] |= meals_covered(order, windows)
        checks = latest_checks(building, today)

    groups = []
    unfed_count = 0
    unresolved_count = 0
    checked_count = 0
    for w in closed_windows:
        entries = []
        counts = {'unchecked': 0, 'follow_up': 0, 'ok': 0}
        for r in residents:
            if w['meal_type'] in fed.get(r.id, ()):
                continue
            check = checks.get((r.id, w['meal_type']))
            state = _miss_state(check)
            counts[state] += 1
            entries.append({'resident': r, 'check': check, 'state': state})
        unfed_count += len(entries)
        unresolved = counts['unchecked'] + counts['follow_up']
        unresolved_count += unresolved
        checked_count += counts['follow_up'] + counts['ok']
        groups.append({
            **w,
            'entries': entries,
            'total': len(residents),
            'fed_count': len(residents) - len(entries),
            'unchecked': counts['unchecked'],
            'follow_up': counts['follow_up'],
            'ok': counts['ok'],
            'unresolved': unresolved,
        })

    return {
        'evaluated_at': now,
        'windows': windows,
        'groups': groups,
        'unfed_count': unfed_count,
        'unresolved_count': unresolved_count,
        'checked_count': checked_count,
        'resident_total': len(residents),
        'upcoming': [w for w in windows if current_time < w['end']],
    }
