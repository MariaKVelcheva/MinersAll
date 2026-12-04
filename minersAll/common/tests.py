from datetime import date

from django.core.exceptions import FieldDoesNotExist
from django.test import SimpleTestCase, TestCase
from django.urls import reverse, reverse_lazy

from minersAll.accounts.models import HealthUser

from minersAll.common.science_notes import SCIENCE_NOTES


class HomeViewTests(TestCase):

    url = reverse_lazy("home")

    def test_visitor_is_invited_to_sign_up(self):
        response = self.client.get(self.url)
        self.assertContains(response, reverse("signup"))

    def test_incomplete_profile_is_asked_to_finish_it(self):
        user = HealthUser.objects.create_user("kiara", "kiara@example.com", "Graphite-Chalk-26")
        self.client.force_login(user)
        response = self.client.get(self.url)
        self.assertContains(response, "Complete your profile")

    def test_complete_profile_is_not_asked_again(self):
        user = HealthUser.objects.create_user(
            "kiara",
            "kiara@example.com",
            "Graphite-Chalk-26",
            date_of_birth=date(1992, 5, 5),
            sex="F",
            activity_level="moderate",
        )
        self.client.force_login(user)
        response = self.client.get(self.url)
        self.assertNotContains(response, "Complete your profile")


class ScienceNotesTests(SimpleTestCase):

    def test_every_note_explains_a_real_user_field(self):
        for field in SCIENCE_NOTES:
            with self.subTest(field=field):
                try:
                    HealthUser._meta.get_field(field)
                except FieldDoesNotExist:
                    self.fail(f"'{field}' is not a field of HealthUser")

    def test_every_note_is_complete_and_sourced(self):
        for field, note in SCIENCE_NOTES.items():
            with self.subTest(field=field):
                for key in ("question", "text", "source", "url"):
                    self.assertTrue(note.get(key), f"missing '{key}'")
                self.assertTrue(note["url"].startswith("https://"))

