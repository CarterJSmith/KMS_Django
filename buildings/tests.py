import os
from unittest.mock import patch

from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, TestCase, override_settings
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


class LoginCsrfTests(TestCase):
    @override_settings(CSRF_COOKIE_SECURE=False)
    def test_http_login_post_accepts_csrf_cookie(self):
        client = Client(enforce_csrf_checks=True)
        login_url = reverse('login')

        get_response = client.get(login_url)
        self.assertEqual(get_response.status_code, 200)
        csrf_cookie = get_response.cookies['csrftoken']
        self.assertFalse(csrf_cookie['secure'])

        post_response = client.post(
            login_url,
            {
                'username': 'unknown-user',
                'password': 'incorrect-password',
                'csrfmiddlewaretoken': csrf_cookie.value,
            },
        )
        self.assertEqual(post_response.status_code, 200)


class CreateDefaultAdminCommandTests(TestCase):
    bootstrap_environment = {
        "BOOTSTRAP_ADMIN_USERNAME": "initial-admin",
        "BOOTSTRAP_ADMIN_EMAIL": "admin@example.invalid",
        "BOOTSTRAP_ADMIN_PASSWORD": "safe-generated-password",
    }

    @patch.dict(os.environ, bootstrap_environment)
    def test_creates_a_superuser_from_environment(self):
        call_command("create_default_admin")

        user = User.objects.get(username="initial-admin")
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.check_password("safe-generated-password"))

    @patch.dict(os.environ, bootstrap_environment)
    def test_existing_superuser_is_not_reset_on_subsequent_startup(self):
        user = User.objects.create_superuser(
            username="initial-admin",
            email="old@example.invalid",
            password="user-changed-password",
        )

        call_command("create_default_admin")

        user.refresh_from_db()
        self.assertTrue(user.check_password("user-changed-password"))
        self.assertEqual(user.email, "old@example.invalid")

    @patch.dict(
        os.environ,
        {
            "BOOTSTRAP_ADMIN_USERNAME": "",
            "BOOTSTRAP_ADMIN_EMAIL": "",
            "BOOTSTRAP_ADMIN_PASSWORD": "",
        },
    )
    def test_skips_when_bootstrap_is_not_configured(self):
        call_command("create_default_admin")
        self.assertEqual(User.objects.count(), 0)

    @patch.dict(os.environ, bootstrap_environment)
    def test_rejects_an_existing_non_superuser_with_the_bootstrap_username(self):
        User.objects.create_user(username="initial-admin")

        with self.assertRaisesMessage(CommandError, "refusing to change its privileges"):
            call_command("create_default_admin")
