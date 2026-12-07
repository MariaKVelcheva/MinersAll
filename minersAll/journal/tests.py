from datetime import date, timedelta
from decimal import Decimal

from django.db import IntegrityError
from django.test import TestCase

from minersAll.accounts.models import HealthUser
from minersAll.foods.models import Food, FoodNutrient
from minersAll.journal.models import FoodLog
from minersAll.journal.summary import NutrientTotal, daily_summary
from minersAll.nutrients.models import Nutrient

TODAY = date.today()


def birth_date_for_age(age):
    return date(TODAY.year - age, TODAY.month, 1)


class DailySummaryTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = HealthUser.objects.create_user(
            "kiara", "kiara@example.com", "Graphite-Chalk-26",
            date_of_birth=birth_date_for_age(34), sex="F", activity_level="moderate",
        )
        cls.iron = Nutrient.objects.get(code="iron")
        cls.calcium = Nutrient.objects.get(code="calcium")
        cls.thiamin = Nutrient.objects.get(code="thiamin")

        cls.lentils = Food.objects.create(ciqual_code=1, name_en="Lentils, cooked")
        cls.carrot = Food.objects.create(ciqual_code=2, name_en="Carrot, raw")
        cls.water = Food.objects.create(ciqual_code=3, name_en="Water")

        def value(food, nutrient, amount, qualifier=FoodNutrient.Qualifier.EXACT):
            FoodNutrient.objects.create(
                food=food,
                nutrient=nutrient,
                amount_per_100g=Decimal(amount) if amount is not None else None,
                qualifier=qualifier,
            )

        value(cls.lentils, cls.iron, "3.3")
        value(cls.lentils, cls.calcium, "19")
        value(cls.lentils, cls.thiamin, "0.17")
        value(cls.carrot, cls.iron, "0.25", FoodNutrient.Qualifier.LESS_THAN)
        value(cls.carrot, cls.calcium, "36.2")
        value(cls.water, cls.iron, None, FoodNutrient.Qualifier.TRACES)

    def log(self, food, grams, user=None, day=TODAY):
        return FoodLog.objects.create(
            user=user or self.user, food=food, grams=Decimal(grams), eaten_on=day,
        )

    def total_for(self, nutrient, user=None):
        totals = daily_summary(user or self.user, TODAY)
        return next(total for total in totals if total.nutrient == nutrient)

    def test_amount_is_scaled_from_100_g_to_the_portion(self):
        self.log(self.lentils, "200")
        self.assertEqual(self.total_for(self.iron).amount, Decimal("6.6"))

    def test_portions_of_the_same_day_add_up(self):
        self.log(self.lentils, "100")
        self.log(self.lentils, "50")
        self.assertEqual(self.total_for(self.calcium).amount, Decimal("28.5"))

    def test_other_days_and_other_users_are_ignored(self):
        someone = HealthUser.objects.create_user("other", "other@example.com", "Graphite-Chalk-26")
        self.log(self.lentils, "100", user=someone)
        self.log(self.lentils, "100", day=TODAY - timedelta(days=1))
        self.log(self.lentils, "100")
        self.assertEqual(self.total_for(self.iron).amount, Decimal("3.3"))

    def test_below_detection_counts_as_zero_and_is_flagged(self):
        self.log(self.carrot, "200")
        total = self.total_for(self.iron)
        self.assertEqual(total.amount, Decimal("0"))
        self.assertTrue(total.below_detection)

    def test_traces_count_as_zero_and_are_flagged(self):
        self.log(self.water, "500")
        self.assertTrue(self.total_for(self.iron).below_detection)

    def test_food_without_a_value_is_flagged_as_missing_data(self):
        self.log(self.carrot, "100")
        total = self.total_for(self.thiamin)
        self.assertEqual(total.amount, Decimal("0"))
        self.assertTrue(total.missing_data)

    def test_target_and_percent_come_from_the_user_profile(self):
        self.log(self.lentils, "200")
        total = self.total_for(self.iron)
        self.assertEqual(total.target, Decimal("16"))
        self.assertEqual(total.percent, 41)
        self.assertEqual(total.status, NutrientTotal.IN_RANGE)

    def test_fill_never_goes_above_100(self):
        self.log(self.lentils, "1000")
        total = self.total_for(self.iron)
        self.assertEqual(total.percent, 206)
        self.assertEqual(total.fill, 100)

    def test_empty_day_is_empty(self):
        self.assertEqual(self.total_for(self.iron).status, NutrientTotal.EMPTY)

    def test_above_the_limit_is_over(self):
        self.log(self.lentils, "1300")
        self.assertEqual(self.total_for(self.iron).status, NutrientTotal.OVER)

    def test_no_official_target_is_reported_as_such(self):
        very_active_teen = HealthUser.objects.create_user(
            "teen", "teen@example.com", "Graphite-Chalk-26",
            date_of_birth=birth_date_for_age(16), sex="F", activity_level="very_active",
        )
        self.log(self.lentils, "100", user=very_active_teen)
        total = self.total_for(self.thiamin, user=very_active_teen)
        self.assertIsNone(total.target)
        self.assertEqual(total.status, NutrientTotal.NO_TARGET)


class FoodLogModelTests(TestCase):

    def test_grams_must_be_positive(self):
        user = HealthUser.objects.create_user("kiara", "kiara@example.com", "Graphite-Chalk-26")
        food = Food.objects.create(ciqual_code=1, name_en="Lentils, cooked")
        with self.assertRaises(IntegrityError):
            FoodLog.objects.create(user=user, food=food, grams=Decimal("0"))

