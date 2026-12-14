from django.test import TestCase
from django.contrib.auth.models import Group
from django.urls import reverse
from django.utils import timezone
from decimal import Decimal

from buildings.models import COOK_GROUP, Building, User
from menus.models import Menu, MenuItem
from Resident.models import Resident

from .forms import MealWindowsForm
from .models import (
    Notification,
    Order,
    OrderItem,
    OrderStatusChange,
    WellnessCheck,
)
from .reports import unfed_report


class OrderViewTests(TestCase):
    def setUp(self):
        self.building = Building.objects.create(name='North House')
        self.customer = User.objects.create_user(
            username='customer',
            building=self.building,
        )
        self.cook = User.objects.create_user(
            username='cook',
            building=self.building,
        )
        cook_group, _ = Group.objects.get_or_create(name=COOK_GROUP)
        self.cook.groups.add(cook_group)
        self.menu = Menu.objects.create(
            building=self.building,
            name='Always Available',
            is_static=True,
        )
        self.item = MenuItem.objects.create(
            menu=self.menu,
            name='Soup',
            price=Decimal('3.25'),
        )

    def test_order_submission_creates_line_items_and_calculates_total(self):
        self.client.force_login(self.customer)

        response = self.client.post(
            reverse('place_order', args=[self.building.slug]),
            {
                'customer_name': 'Customer',
                'resident': '',
                'delivery_location': '',
                'items': [str(self.item.pk)],
                f'qty_{self.item.pk}': '2',
                f'note_{self.item.pk}': 'No salt',
                'notes': 'Deliver after lunch',
            },
        )

        order = Order.objects.get(created_by=self.customer)
        line_item = order.line_items.get()
        self.assertRedirects(
            response,
            reverse('my_orders', args=[self.building.slug]),
        )
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(order.total, Decimal('6.50'))
        self.assertEqual(line_item.quantity, 2)
        self.assertEqual(line_item.notes, 'No salt')
        self.assertEqual(order.notes, 'Deliver after lunch')

    def test_order_without_selected_items_is_not_saved(self):
        self.client.force_login(self.customer)

        response = self.client.post(
            reverse('place_order', args=[self.building.slug]),
            {'customer_name': 'Customer', 'items': []},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Please select at least one item.')
        self.assertFalse(Order.objects.exists())

    def test_ready_status_change_creates_audit_record_and_notification(self):
        order = Order.objects.create(
            building=self.building,
            customer_name='Customer',
            created_by=self.customer,
        )
        OrderItem.objects.create(
            order=order,
            menu_item=self.item,
            menu_item_name=self.item.name,
            price=self.item.price,
            quantity=1,
        )
        self.client.force_login(self.cook)

        response = self.client.post(
            reverse(
                'order_update_status',
                args=[self.building.slug, order.pk],
            ),
            {'status': Order.Status.READY},
        )

        order.refresh_from_db()
        change = OrderStatusChange.objects.get(order=order)
        notification = Notification.objects.get(order=order)
        self.assertRedirects(
            response,
            reverse('order_board', args=[self.building.slug]),
        )
        self.assertEqual(order.status, Order.Status.READY)
        self.assertEqual(change.old_status, Order.Status.PENDING)
        self.assertEqual(change.new_status, Order.Status.READY)
        self.assertEqual(change.changed_by, self.cook)
        self.assertEqual(notification.user, self.customer)


class OrderFormTests(TestCase):
    def test_meal_window_end_must_be_after_start(self):
        form = MealWindowsForm(data={
            'breakfast_start': '08:00',
            'breakfast_end': '08:00',
            'lunch_start': '11:00',
            'lunch_end': '14:00',
            'dinner_start': '17:00',
            'dinner_end': '20:00',
        })

        self.assertFalse(form.is_valid())
        self.assertIn(
            'Breakfast end time must be after its start time.',
            form.errors['breakfast_end'],
        )


class UnfedReportTests(TestCase):
    def test_report_counts_fulfilled_meal_and_follow_up_check(self):
        building = Building.objects.create(name='North House')
        checked_by = User.objects.create_user(
            username='manager',
            building=building,
        )
        fed_resident = Resident.objects.create(
            building=building,
            firstname='Fed',
            lastname='Resident',
            roomNum='1',
        )
        missed_resident = Resident.objects.create(
            building=building,
            firstname='Missed',
            lastname='Resident',
            roomNum='2',
        )
        menu = Menu.objects.create(
            building=building,
            name='Lunch',
            is_static=True,
        )
        lunch_item = MenuItem.objects.create(
            menu=menu,
            name='Sandwich',
            meal_type=MenuItem.MealType.LUNCH,
            price=Decimal('5.00'),
        )
        order = Order.objects.create(
            building=building,
            resident=fed_resident,
            customer_name='Fed Resident',
            status=Order.Status.FULFILLED,
        )
        OrderItem.objects.create(
            order=order,
            menu_item=lunch_item,
            menu_item_name=lunch_item.name,
            price=lunch_item.price,
        )
        now = timezone.localtime().replace(
            hour=23,
            minute=30,
            second=0,
            microsecond=0,
        )
        WellnessCheck.objects.create(
            resident=missed_resident,
            building=building,
            date=now.date(),
            meal_type=MenuItem.MealType.LUNCH,
            note='Needs follow-up tomorrow.',
            outcome=WellnessCheck.Outcome.FOLLOW_UP,
            checked_by=checked_by,
        )

        report = unfed_report(building, now=now)

        lunch = next(
            group for group in report['groups']
            if group['meal_type'] == MenuItem.MealType.LUNCH
        )
        self.assertEqual(lunch['total'], 2)
        self.assertEqual(lunch['fed_count'], 1)
        self.assertEqual(
            [entry['resident'] for entry in lunch['entries']],
            [missed_resident],
        )
        self.assertEqual(lunch['follow_up'], 1)
        self.assertEqual(lunch['unresolved'], 1)
