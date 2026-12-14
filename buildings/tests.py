from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from .models import (
    ADMIN_GROUP,
    COOK_GROUP,
    MANAGER_GROUP,
    SUPPORT_GROUP,
    Building,
    User,
)


class BuildingAccessTests(TestCase):
    def setUp(self):
        self.building = Building.objects.create(name='North House')
        self.other_building = Building.objects.create(name='South House')
        self.manager = User.objects.create_user(
            username='manager',
            building=self.building,
        )
        manager_group, _ = Group.objects.get_or_create(name=MANAGER_GROUP)
        self.manager.groups.add(manager_group)

    def test_building_access_is_scoped_to_assigned_or_managed_buildings(self):
        director = User.objects.create_user(username='director')
        director_group, _ = Group.objects.get_or_create(name=ADMIN_GROUP)
        director.groups.add(director_group)
        director.managed_buildings.add(self.building)

        support = User.objects.create_user(username='support')
        support_group, _ = Group.objects.get_or_create(name=SUPPORT_GROUP)
        support.groups.add(support_group)
        superuser = User.objects.create_superuser(
            username='root',
            email='root@example.com',
            password='test-password',
        )

        self.assertTrue(self.manager.can_access_building(self.building))
        self.assertFalse(self.manager.can_access_building(self.other_building))
        self.assertTrue(director.can_access_building(self.building))
        self.assertFalse(director.can_access_building(self.other_building))
        self.assertTrue(support.can_access_building(self.other_building))
        self.assertTrue(superuser.can_access_building(self.other_building))

    def test_role_powers_are_scoped_and_exclude_support_from_account_management(self):
        cook = User.objects.create_user(
            username='cook',
            building=self.building,
        )
        cook_group, _ = Group.objects.get_or_create(name=COOK_GROUP)
        cook.groups.add(cook_group)
        support = User.objects.create_user(username='support')
        support_group, _ = Group.objects.get_or_create(name=SUPPORT_GROUP)
        support.groups.add(support_group)

        self.assertTrue(self.manager.has_manager_powers(self.building))
        self.assertTrue(self.manager.can_manage_accounts(self.building))
        self.assertFalse(self.manager.has_manager_powers(self.other_building))
        self.assertTrue(cook.has_cook_powers(self.building))
        self.assertFalse(cook.has_manager_powers(self.building))
        self.assertTrue(support.has_manager_powers(self.building))
        self.assertFalse(support.can_manage_accounts(self.building))

    def test_dashboard_hides_unassigned_buildings(self):
        self.client.force_login(self.manager)

        own_response = self.client.get(
            reverse('building_dashboard', args=[self.building.slug])
        )
        other_response = self.client.get(
            reverse('building_dashboard', args=[self.other_building.slug])
        )

        self.assertEqual(own_response.status_code, 200)
        self.assertEqual(other_response.status_code, 404)
