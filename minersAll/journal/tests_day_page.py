from decimal import Decimal

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from minersAll.accounts.models import HealthUser
from minersAll.foods.models import Food, FoodNutrient
from minersAll.journal.food_details import logged_foods
from minersAll.journal.models import FoodLog
from minersAll.journal.summary import daily_summary
from minersAll.nutrients.models import Nutrient
from minersAll.supplements.models import Product

HTMX = {"HX-Request": "true"}


class DayPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.today = timezone.localdate()
        cls.user = HealthUser.objects.create_user(
            "kiara", "kiara@example.com", "Graphite-Chalk-26",
            date_of_birth=cls.today.replace(year=cls.today.year - 30, day=1), sex="F", activity_level="moderate",
        )
        cls.lentils = Food.objects.create(ciqual_code=1, name_en="Lentils, green, cooked")
        cls.carrot = Food.objects.create(ciqual_code=2, name_en="Carrot, raw")
        cls.set_value(cls.lentils, "iron", "3.2")
        cls.set_value(cls.lentils, "zinc", "0.01")
        cls.set_value(cls.lentils, "copper", "0.05", FoodNutrient.Qualifier.LESS_THAN)
        cls.set_value(cls.carrot, "iron", "0.3")

    @staticmethod
    def set_value(food, code, amount, qualifier=FoodNutrient.Qualifier.EXACT):
        FoodNutrient.objects.create(
            food=food, nutrient=Nutrient.objects.get(code=code), amount_per_100g=Decimal(amount), qualifier=qualifier,
        )

    def setUp(self):
        self.client.force_login(self.user)

    def log(self, food, grams):
        return FoodLog.objects.create(user=self.user, food=food, grams=Decimal(grams))

    def described(self, *logs):
        return logged_foods(logs, daily_summary(self.user, self.today))

    def line(self, food, code):
        return next(line for _, lines in food.groups for line in lines if line.nutrient.code == code)

    def test_the_foods_add_up_to_the_day(self):
        foods = self.described(self.log(self.lentils, "250"), self.log(self.carrot, "100"))
        amounts = [self.line(food, "iron").part.amount for food in foods]
        self.assertEqual(amounts, [Decimal("8"), Decimal("0.3")])
        iron = next(t for t in daily_summary(self.user, self.today) if t.nutrient.code == "iron")
        self.assertEqual(sum(amounts), iron.amount)

    def test_the_same_food_logged_twice_keeps_two_amounts(self):
        foods = self.described(self.log(self.lentils, "100"), self.log(self.lentils, "200"))
        self.assertEqual([self.line(food, "iron").part.amount for food in foods], [Decimal("3.2"), Decimal("6.4")])

    def test_missing_and_unmeasured_values_are_not_shown_as_zero(self):
        food, = self.described(self.log(self.lentils, "100"))
        self.assertEqual(self.line(food, "copper").no_amount_label, "too little to measure")
        self.assertEqual(self.line(food, "calcium").no_amount_label, "no data")
        self.assertIsNone(self.line(food, "calcium").percent)

    def test_highlights_leave_out_what_rounds_to_zero(self):
        food, = self.described(self.log(self.lentils, "100"))
        self.assertEqual([line.nutrient.code for line in food.highlights], ["iron"])

    def count_queries(self):
        with CaptureQueriesContext(connection) as queries:
            self.client.get(reverse("journal"))
        return len(queries)

    def test_more_foods_do_not_add_queries(self):
        self.log(self.lentils, "100")
        with_one_food = self.count_queries()
        self.log(self.carrot, "100")
        self.assertEqual(self.count_queries(), with_one_food)

    def test_logging_comes_before_the_readings(self):
        content = self.client.get(reverse("journal")).content.decode()
        places = [content.index(f'id="{part}"') for part in ("day-add", "day-log", "day-supplements", "day-summary")]
        self.assertEqual(places, sorted(places))

    def test_adding_a_food_empties_the_search_and_marks_the_new_line(self):
        url = reverse("journal_add", args=[self.today])
        response = self.client.post(url, {"food": self.lentils.pk, "grams": "100", "q": "lentils"}, headers=HTMX)
        self.assertContains(response, 'id="day-add"')
        self.assertContains(response, "sample--new", count=1)
        self.assertNotContains(response, 'value="lentils"')

    def test_a_refused_weight_keeps_the_search(self):
        url = reverse("journal_add", args=[self.today])
        response = self.client.post(url, {"food": self.lentils.pk, "grams": "100000"}, headers=HTMX)
        self.assertContains(response, "between 0.1 and 99,999.9 g")
        self.assertNotContains(response, 'id="day-add"')

    def test_ten_units_are_written_as_ten(self):
        product = Product.objects.create(name="Magnesium", dose_unit=Product.DoseUnit.TABLET, owner=self.user)
        url = reverse("journal_add_supplement", args=[self.today])
        response = self.client.post(url, {"product": product.pk, "units": "10"}, headers=HTMX)
        self.assertContains(response, "Added 10 × Magnesium.")

