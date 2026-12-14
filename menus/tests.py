from django.test import TestCase
from django.contrib.auth.models import Group
from django.urls import reverse

from buildings.models import COOK_GROUP, MANAGER_GROUP, Building, User

from .forms import MenuForm
from .models import Menu


class MenuFormTests(TestCase):
    def test_non_static_menu_requires_an_ordered_date_range(self):
        missing_dates = MenuForm(data={
            'name': 'Spring Menu',
            'is_static': '',
            'start_date': '',
            'end_date': '',
        })
        reversed_dates = MenuForm(data={
            'name': 'Spring Menu',
            'is_static': '',
            'start_date': '2026-04-30',
            'end_date': '2026-04-01',
        })

        self.assertFalse(missing_dates.is_valid())
        self.assertIn(
            'Start date and end date are required for non-static menus.',
            missing_dates.non_field_errors(),
        )
        self.assertFalse(reversed_dates.is_valid())
        self.assertIn(
            'End date must be after start date.',
            reversed_dates.non_field_errors(),
        )

    def test_static_menu_can_be_created_without_dates(self):
        form = MenuForm(data={
            'name': 'Always Available',
            'is_static': 'on',
            'start_date': '',
            'end_date': '',
        })

        self.assertTrue(form.is_valid(), form.errors)
        self.assertTrue(form.cleaned_data['is_static'])
        self.assertIsNone(form.cleaned_data['start_date'])
        self.assertIsNone(form.cleaned_data['end_date'])


class MenuViewTests(TestCase):
    def setUp(self):
        self.building = Building.objects.create(name='North House')
        self.manager = User.objects.create_user(
            username='manager',
            building=self.building,
        )
        manager_group, _ = Group.objects.get_or_create(name=MANAGER_GROUP)
        self.manager.groups.add(manager_group)

    def test_manager_can_create_a_building_scoped_static_menu(self):
        self.client.force_login(self.manager)

        response = self.client.post(
            reverse('menu_create', args=[self.building.slug]),
            {
                'name': 'Always Available',
                'is_static': 'on',
                'start_date': '',
                'end_date': '',
            },
        )

        menu = Menu.objects.get(name='Always Available')
        self.assertRedirects(
            response,
            reverse('menu_detail', args=[self.building.slug, menu.pk]),
        )
        self.assertEqual(menu.building, self.building)
        self.assertEqual(menu.created_by, self.manager)
        self.assertIsNone(menu.start_date)
        self.assertIsNone(menu.end_date)

    def test_cook_cannot_access_manager_only_menu_views(self):
        cook = User.objects.create_user(
            username='cook',
            building=self.building,
        )
        cook_group, _ = Group.objects.get_or_create(name=COOK_GROUP)
        cook.groups.add(cook_group)
        self.client.force_login(cook)

        response = self.client.get(
            reverse('menu_list', args=[self.building.slug])
        )

        self.assertEqual(response.status_code, 403)
