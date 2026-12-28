from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from minersAll.accounts.models import HealthUser
from minersAll.foods.models import Food
from minersAll.journal import demo
from minersAll.journal.models import FoodLog
from minersAll.supplements.models import Product, SupplementLog


class DemoTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        codes = {code for day in demo.DAYS for code, _ in day}
        Food.objects.bulk_create(Food(ciqual_code=code, name_en=f"Food {code}") for code in codes)

    def start(self):
        return self.client.post(reverse("demo"))

    def test_the_button_opens_a_filled_in_day(self):
        response = self.start()
        self.assertRedirects(response, reverse("journal"))
        user = HealthUser.objects.get()
        self.assertTrue(user.is_demo)
        self.assertTrue(user.has_complete_profile)
        self.assertFalse(user.has_usable_password())
        self.assertEqual(user.food_logs.count(), sum(len(day) for day in demo.DAYS))
        self.assertEqual(user.supplement_logs.count(), len(demo.PRODUCTS))

    def test_each_visitor_gets_their_own_account(self):
        self.start()
        self.client.logout()
        self.start()
        self.assertEqual(HealthUser.objects.filter(is_demo=True).count(), 2)

    def test_opening_the_address_creates_nothing(self):
        self.assertEqual(self.client.get(reverse("demo")).status_code, 405)
        self.assertFalse(HealthUser.objects.exists())

    def test_someone_logged_in_keeps_their_own_account(self):
        user = HealthUser.objects.create_user("kiara", "kiara@example.com", "Graphite-Chalk-26")
        self.client.force_login(user)
        self.start()
        self.assertEqual(list(HealthUser.objects.all()), [user])

    def test_expired_demos_are_deleted_with_their_data_but_real_users_never(self):
        real = HealthUser.objects.create_user("kiara", "kiara@example.com", "Graphite-Chalk-26")
        old = demo.create_demo_user()
        recent = demo.create_demo_user()
        long_ago = timezone.now() - timedelta(days=30)
        HealthUser.objects.filter(pk__in=[real.pk, old.pk]).update(date_joined=long_ago)

        demo.delete_old_demos()

        self.assertCountEqual(HealthUser.objects.all(), [real, recent])
        self.assertFalse(FoodLog.objects.filter(user_id=old.pk).exists())
        self.assertFalse(Product.objects.filter(owner_id=old.pk).exists())
        self.assertFalse(SupplementLog.objects.filter(user_id=old.pk).exists())

    def test_the_number_of_demos_is_capped(self):
        with patch.object(demo, "MAX_ACCOUNTS", 2):
            for _ in range(4):
                self.start()
                self.client.logout()
        self.assertEqual(HealthUser.objects.filter(is_demo=True).count(), 2)

    def test_a_missing_food_is_logged_and_skipped(self):
        Food.objects.filter(ciqual_code=32140).delete()
        with self.assertLogs("minersAll.journal.demo", "WARNING") as logs:
            self.start()
        self.assertIn("32140", logs.output[0])
        self.assertEqual(FoodLog.objects.count(), sum(len(day) for day in demo.DAYS) - 1)

    def test_a_demo_can_be_deleted_without_a_password(self):
        self.start()
        self.assertRedirects(self.client.post(reverse("delete_account")), reverse("home"))
        self.assertFalse(HealthUser.objects.exists())

    def test_only_demo_accounts_show_the_note(self):
        self.assertNotContains(self.client.get(reverse("home")), "demo-note")
        self.start()
        self.assertContains(self.client.get(reverse("journal")), "demo-note")

        