from django.test import TestCase
from django.urls import reverse

from buildings.models import Building, User

from .forms import PreferencesField, ResidentForm
from .models import Resident


class ResidentFormTests(TestCase):
    def test_preferences_are_displayed_and_cleaned_as_comma_separated_tags(self):
        field = PreferencesField(required=False)
        self.assertEqual(
            field.prepare_value(['No Dairy', 'Small Portions']),
            'No Dairy, Small Portions',
        )
        self.assertEqual(
            field.clean(' No Dairy, , Small Portions '),
            ['No Dairy', 'Small Portions'],
        )

    def test_resident_form_accepts_empty_preferences(self):
        form = ResidentForm(data={
            'firstname': 'Casey',
            'lastname': 'Jones',
            'roomNum': '12A',
            'preferences': '',
        })

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data['preferences'], [])


class ResidentViewTests(TestCase):
    def setUp(self):
        self.building = Building.objects.create(name='North House')
        self.other_building = Building.objects.create(name='South House')
        self.admin = User.objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='test-password',
        )

    def test_superuser_can_add_a_resident_to_the_selected_building(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse('resident_add', args=[self.building.slug]),
            {
                'firstname': 'Casey',
                'lastname': 'Jones',
                'roomNum': '12A',
                'preferences': 'No Dairy, Small Portions',
            },
        )

        resident = Resident.objects.get(firstname='Casey')
        self.assertRedirects(
            response,
            reverse('resident_list', args=[self.building.slug]),
        )
        self.assertEqual(resident.building, self.building)
        self.assertEqual(
            resident.preferences,
            ['No Dairy', 'Small Portions'],
        )

    def test_resident_detail_cannot_cross_building_boundary(self):
        resident = Resident.objects.create(
            building=self.other_building,
            firstname='Taylor',
            lastname='Smith',
            roomNum='8',
        )
        staff = User.objects.create_user(
            username='staff',
            building=self.building,
        )
        self.client.force_login(staff)

        response = self.client.get(
            reverse(
                'resident_detail',
                args=[self.building.slug, resident.pk],
            )
        )

        self.assertEqual(response.status_code, 404)
