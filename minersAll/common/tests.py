import os
from datetime import date
from unittest.mock import patch

from django.core.exceptions import FieldDoesNotExist, ImproperlyConfigured
from django.test import SimpleTestCase, TestCase
from django.urls import reverse, reverse_lazy

from minersAll import settings as project_settings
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


class SettingsValidationTests(SimpleTestCase):

    def test_require_non_empty_env_rejects_missing_or_blank(self):
        for env in ({}, {"TEST_VAR": "   "}):
            with self.subTest(env=env), patch.dict(os.environ, env, clear=True):
                with self.assertRaises(ImproperlyConfigured):
                    project_settings._require_non_empty_env("TEST_VAR")

    def test_parse_bool_env_accepts_valid_values_and_rejects_invalid(self):
        with patch.dict(os.environ, {"FLAG": "yes"}, clear=True):
            self.assertTrue(project_settings._parse_bool_env("FLAG"))
        with patch.dict(os.environ, {"FLAG": "0"}, clear=True):
            self.assertFalse(project_settings._parse_bool_env("FLAG", default=True))
        with patch.dict(os.environ, {"FLAG": "maybe"}, clear=True):
            with self.assertRaises(ImproperlyConfigured):
                project_settings._parse_bool_env("FLAG")

    def test_parse_port_env_validates_range(self):
        with patch.dict(os.environ, {"PORT": "5432"}, clear=True):
            self.assertEqual(project_settings._parse_port_env("PORT"), "5432")
        for invalid in ("abc", "0", "70000"):
            with self.subTest(invalid=invalid), patch.dict(os.environ, {"PORT": invalid}, clear=True):
                with self.assertRaises(ImproperlyConfigured):
                    project_settings._parse_port_env("PORT")

    def test_build_database_config_supports_postgres_sqlite_and_rejects_invalid(self):
        with patch.dict(os.environ, {}, clear=True):
            config = project_settings._build_database_config()
            self.assertEqual(config["ENGINE"], "django.db.backends.postgresql")

        with patch.dict(os.environ, {"DB_ENGINE": "sqlite3", "DB_NAME": "db.sqlite3"}, clear=True):
            config = project_settings._build_database_config()
            self.assertEqual(config["ENGINE"], "django.db.backends.sqlite3")
            self.assertEqual(config["NAME"], project_settings.BASE_DIR / "db.sqlite3")

        with patch.dict(os.environ, {"DB_ENGINE": "mysql"}, clear=True):
            with self.assertRaises(ImproperlyConfigured):
                project_settings._build_database_config()

