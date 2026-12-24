from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

from django.db import IntegrityError, connection
from django.test import TestCase, SimpleTestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from minersAll.accounts.models import HealthUser
from minersAll.foods.models import Food, FoodNutrient
from minersAll.journal.interactions import SUPPLEMENT_INTERACTIONS, COMPETES, HELPS, supplement_interactions
from minersAll.journal.models import FoodLog
from minersAll.journal.periodic import periodic_table, position, element_at
from minersAll.journal.search import search_foods, stem
from minersAll.journal.summary import NutrientTotal, daily_summary
from minersAll.journal.templatetags.journal_tags import amount
from minersAll.nutrients.models import Nutrient, Source, UpperLimit, NutrientRequirement, IntakeRange, NutrientForm, \
    EnergyRequirement
from minersAll.supplements.models import SupplementLog, Product, ProductIngredient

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

    def test_food_never_goes_over_a_limit_that_only_covers_added_nutrients(self):
        magnesium = Nutrient.objects.get(code="magnesium")
        FoodNutrient.objects.create(food=self.lentils, nutrient=magnesium, amount_per_100g=Decimal("35"))
        self.log(self.lentils, "1000")
        total = self.total_for(magnesium)
        self.assertGreater(total.amount, total.limit.amount)
        self.assertEqual(total.status, NutrientTotal.IN_RANGE)

    def test_sodium_turns_over_above_the_safe_and_adequate_intake(self):
        sodium = Nutrient.objects.get(code="sodium")
        FoodNutrient.objects.create(food=self.lentils, nutrient=sodium, amount_per_100g=Decimal("500"))
        self.log(self.lentils, "400")
        self.assertEqual(self.total_for(sodium).status, NutrientTotal.IN_RANGE)
        self.log(self.lentils, "1")
        self.assertEqual(self.total_for(sodium).status, NutrientTotal.OVER)

    def add_vitamin_a(self, food, total_re, retinol):
        vitamin_a = Nutrient.objects.get(code="vitamin_a")
        FoodNutrient.objects.create(food=food, nutrient=vitamin_a, amount_per_100g=Decimal(total_re))
        FoodNutrient.objects.create(
            food=food, nutrient=Nutrient.objects.get(code="retinol"), amount_per_100g=Decimal(retinol),
        )
        return vitamin_a

    def test_vitamin_a_goes_over_when_retinol_passes_the_limit(self):
        vitamin_a = self.add_vitamin_a(self.lentils, total_re="1000", retinol="1000")
        self.log(self.lentils, "300")
        total = self.total_for(vitamin_a)
        self.assertEqual(total.limited_amount, Decimal("3000"))
        self.assertEqual(total.status, NutrientTotal.IN_RANGE)
        self.log(self.lentils, "1")
        self.assertEqual(self.total_for(vitamin_a).status, NutrientTotal.OVER)

    def test_vitamin_a_from_carotenoids_alone_never_goes_over(self):
        vitamin_a = self.add_vitamin_a(self.carrot, total_re="1000", retinol="0")
        self.log(self.carrot, "1000")
        total = self.total_for(vitamin_a)
        self.assertGreater(total.amount, total.limit.amount)
        self.assertEqual(total.limited_amount, Decimal("0"))
        self.assertEqual(total.status, NutrientTotal.IN_RANGE)

    def test_components_get_no_tile(self):
        codes = {total.nutrient.code for total in daily_summary(self.user, TODAY)}
        self.assertIn("vitamin_a", codes)
        self.assertNotIn("retinol", codes)

    def test_sodium_shows_its_salt_equivalent(self):
        sodium = Nutrient.objects.get(code="sodium")
        FoodNutrient.objects.create(food=self.lentils, nutrient=sodium, amount_per_100g=Decimal("800"))
        self.log(self.lentils, "100")
        self.assertEqual(self.total_for(sodium).salt_grams, Decimal("2"))
        self.assertIsNone(self.total_for(self.iron).salt_grams)

    def test_targets_carry_their_type(self):
        self.assertEqual(self.total_for(self.iron).target_label, "PRI")
        magnesium = self.total_for(Nutrient.objects.get(code="magnesium"))
        self.assertEqual(magnesium.target_label, "AI")
        self.assertEqual(magnesium.target_title, "Adequate intake")
        self.assertEqual(self.total_for(Nutrient.objects.get(code="sodium")).target_label, "safe and adequate")

    def test_niacin_is_a_lower_bound_and_vitamin_d_has_a_note(self):
        self.assertTrue(self.total_for(Nutrient.objects.get(code="niacin")).lower_bound)
        self.assertFalse(self.total_for(self.iron).lower_bound)
        self.assertEqual(self.total_for(Nutrient.objects.get(code="vitamin_d")).target_note, "assumes little sun")

    def test_niacin_shows_both_form_limits_in_plain_mg(self):
        rows = self.total_for(Nutrient.objects.get(code="niacin")).limit_rows
        self.assertEqual(
            [(row.amount, row.unit, row.subject) for row in rows],
            [(Decimal("10"), "mg", "nicotinic acid"), (Decimal("900"), "mg", "nicotinamide")],
        )

    def test_limits_on_one_form_or_added_forms_use_plain_mass(self):
        vitamin_a = self.total_for(Nutrient.objects.get(code="vitamin_a")).limit_rows[0]
        self.assertEqual((vitamin_a.unit, vitamin_a.subject), ("µg", "retinol"))
        folate = self.total_for(Nutrient.objects.get(code="folate")).limit_rows[0]
        self.assertEqual(folate.unit, "µg")
        self.assertEqual(folate.scope, "supplements and fortified foods only")
        sodium = self.total_for(Nutrient.objects.get(code="sodium")).limit_rows[0]
        self.assertEqual((sodium.unit, sodium.kind), ("mg", "safe and adequate intake"))

    def test_no_target_says_why(self):
        very_active_teen = HealthUser.objects.create_user(
            "teen2", "teen2@example.com", "Graphite-Chalk-26",
            date_of_birth=birth_date_for_age(16), sex="F", activity_level="very_active",
        )
        self.assertIn("activity level", self.total_for(self.thiamin, user=very_active_teen).no_target_reason)
        over_79 = HealthUser.objects.create_user(
            "elder", "elder@example.com", "Graphite-Chalk-26",
            date_of_birth=birth_date_for_age(85), sex="F", activity_level="moderate",
        )
        total = self.total_for(self.thiamin, user=over_79)
        self.assertIsNone(total.target)
        self.assertIn("for your age", total.no_target_reason)
        self.assertEqual(self.total_for(self.thiamin).no_target_reason, "")

    def test_missing_limits_say_why(self):
        self.assertEqual(self.total_for(Nutrient.objects.get(code="vitamin_b12")).no_limit_note, "no adverse effects defined")
        self.assertEqual(self.total_for(Nutrient.objects.get(code="potassium")).no_limit_note, "too little data to set one")
        self.assertEqual(self.total_for(self.iron).no_limit_note, "")

    def count_summary_queries(self):
        with CaptureQueriesContext(connection) as queries:
            daily_summary(self.user, TODAY)
        return len(queries)

    def test_query_count_does_not_grow_with_the_number_of_nutrients(self):
        self.log(self.lentils, "100")
        before = self.count_summary_queries()

        extra = Nutrient.objects.create(code="testium", name="Testium", symbol="Ts", kind="mineral", unit="mg")
        source = Source.objects.first()
        NutrientRequirement.objects.create(
            nutrient=extra, sex="F", age_min=18, value_type="pri", amount=Decimal("8"), source=source,
        )
        UpperLimit.objects.create(nutrient=extra, age_min=18, amount=Decimal("25"), source=source)
        IntakeRange.objects.create(nutrient=extra, age_min=18, min_percent=10, max_percent=20, source=source)

        self.assertEqual(self.count_summary_queries(), before)


class MacronutrientSummaryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = HealthUser.objects.create_user(
            "kiara", "kiara@example.com", "Graphite-Chalk-26",
            date_of_birth=birth_date_for_age(34), sex="F", activity_level="moderate",
        )
        cls.energy = Nutrient.objects.get(code="energy")
        cls.protein = Nutrient.objects.get(code="protein")
        cls.carbohydrate = Nutrient.objects.get(code="carbohydrate")
        cls.fat = Nutrient.objects.get(code="fat")
        cls.sugars = Nutrient.objects.get(code="sugars")

    def food(self, code, **values):
        food = Food.objects.create(ciqual_code=code, name_en=f"Food {code}")
        for nutrient_code, amount in values.items():
            FoodNutrient.objects.create(
                food=food, nutrient=getattr(self, nutrient_code), amount_per_100g=Decimal(amount),
            )
        return food

    def eat(self, food, grams="100"):
        FoodLog.objects.create(user=self.user, food=food, grams=Decimal(grams), eaten_on=TODAY)

    def totals(self):
        return {total.nutrient.code: total for total in daily_summary(self.user, TODAY)}

    def test_share_of_energy_uses_the_eu_energy_factors(self):
        self.eat(self.food(1, energy="1000", carbohydrate="30", fat="5"))
        totals = self.totals()
        self.assertEqual(totals["carbohydrate"].energy_share, Decimal("51"))
        self.assertEqual(totals["fat"].energy_share, Decimal("18.5"))

    def test_shares_are_compared_with_efsa_ranges(self):
        self.eat(self.food(1, energy="1000", carbohydrate="30", fat="5"))
        totals = self.totals()
        self.assertEqual(totals["carbohydrate"].status, NutrientTotal.WITHIN)
        self.assertEqual(totals["fat"].status, NutrientTotal.BELOW)

    def test_above_the_range_is_above_not_over(self):
        self.eat(self.food(1, energy="1000", fat="12"))
        self.assertEqual(self.totals()["fat"].status, NutrientTotal.ABOVE)

    def test_range_edges_count_as_within(self):
        self.eat(self.food(1, energy="1700", carbohydrate="45"))
        self.assertEqual(self.totals()["carbohydrate"].status, NutrientTotal.WITHIN)

    def test_shares_use_the_whole_day_of_energy(self):
        self.eat(self.food(1, energy="1000", fat="10"))
        self.eat(self.food(2, energy="1000"))
        self.assertEqual(self.totals()["fat"].energy_share, Decimal("18.5"))

    def test_eating_less_does_not_change_the_status(self):
        food = self.food(1, energy="1000", carbohydrate="30", fat="5")
        self.eat(food, grams="400")
        big_day = {code: (t.energy_share, t.status) for code, t in self.totals().items() if code in ("carbohydrate", "fat")}
        FoodLog.objects.all().delete()
        self.eat(food, grams="50")
        small_day = {code: (t.energy_share, t.status) for code, t in self.totals().items() if code in ("carbohydrate", "fat")}
        self.assertEqual(big_day, small_day)

    def test_no_energy_eaten_means_no_share(self):
        self.eat(self.food(1, energy="0"))
        fat = self.totals()["fat"]
        self.assertIsNone(fat.energy_share)
        self.assertEqual(fat.status, NutrientTotal.NO_TARGET)

    def test_ranges_and_energy_need_no_reason_for_a_missing_target(self):
        totals = self.totals()
        for code in ("carbohydrate", "fat", "energy"):
            with self.subTest(code=code):
                self.assertEqual(totals[code].no_target_reason, "")

    def test_sugars_say_why_they_have_no_target(self):
        reason = self.totals()["sugars"].no_target_reason
        self.assertIn("added and free sugar", reason)
        self.assertIn("fruit and milk", reason)

    def test_protein_and_fibre_keep_their_plain_targets(self):
        self.eat(self.food(1, energy="1000", protein="26"))
        protein = self.totals()["protein"]
        self.assertEqual((protein.target, protein.percent), (Decimal("52"), 50))
        self.assertEqual(protein.status, NutrientTotal.IN_RANGE)

    def test_macronutrient_limit_notes_come_from_their_own_opinions(self):
        totals = self.totals()
        self.assertIn("twice the PRI", totals["protein"].no_limit_note)
        self.assertEqual(totals["sugars"].no_limit_note, "no safe level could be set")
        for code in ("carbohydrate", "fat", "fibre", "energy"):
            with self.subTest(code=code):
                self.assertEqual(totals[code].no_limit_note, "")

    def test_range_label_says_how_the_share_compares(self):
        self.eat(self.food(1, energy="1000", fat="5"))
        self.assertEqual(self.totals()["fat"].range_status_label, "below EFSA's range of 20–35% of energy")

    def test_readings_note_is_short_because_the_range_is_next_to_it(self):
        self.eat(self.food(1, energy="1000", fat="12"))
        self.assertEqual(self.totals()["fat"].range_status_note, "above the range")
        self.assertEqual(self.totals()["energy"].range_status_note, "")

    def test_range_label_says_why_there_is_no_share(self):
        self.eat(self.food(1, fat="5"))
        fat = self.totals()["fat"]
        self.assertEqual(fat.status, NutrientTotal.NO_TARGET)
        self.assertIn("energy", fat.range_status_label)

    def test_within_the_range_fills_the_tile(self):
        self.eat(self.food(1, energy="1000", carbohydrate="30"))
        self.assertEqual(self.totals()["carbohydrate"].fill, 100)

    def test_energy_is_also_given_in_kcal(self):
        self.eat(self.food(1, energy="4184"))
        totals = self.totals()
        self.assertEqual(totals["energy"].kcal, Decimal("1000"))
        self.assertIsNone(totals["fat"].kcal)


class FoodLogModelTests(TestCase):

    def test_grams_must_be_positive(self):
        user = HealthUser.objects.create_user("kiara", "kiara@example.com", "Graphite-Chalk-26")
        food = Food.objects.create(ciqual_code=1, name_en="Lentils, cooked")
        with self.assertRaises(IntegrityError):
            FoodLog.objects.create(user=user, food=food, grams=Decimal("0"))


class JournalViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = HealthUser.objects.create_user(
            "kiara", "kiara@example.com", "Graphite-Chalk-26",
            date_of_birth=birth_date_for_age(34), sex="F", activity_level="moderate",
        )
        cls.lentils = Food.objects.create(ciqual_code=1, name_en="Lentils, green, cooked")
        cls.carrot = Food.objects.create(ciqual_code=2, name_en="Carrot, raw")
        FoodNutrient.objects.create(
            food=cls.lentils, nutrient=Nutrient.objects.get(code="iron"), amount_per_100g=Decimal("3.3"),
        )

    def setUp(self):
        self.client.force_login(self.user)

    def htmx_post(self, url, data):
        return self.client.post(url, data, headers={"HX-Request": "true"})

    def test_journal_needs_a_complete_profile(self):
        self.client.logout()
        incomplete = HealthUser.objects.create_user("new", "new@example.com", "Graphite-Chalk-26")
        self.client.force_login(incomplete)
        self.assertRedirects(self.client.get(reverse("journal")), reverse("onboarding"))

    def test_minerals_sit_in_a_periodic_table_with_ghost_elements(self):
        response = self.client.get(reverse("journal"))
        self.assertContains(response, 'class="periodic"')
        self.assertContains(response, '<span class="ghost-tile__symbol">Cl</span>', html=False)

    def test_each_tile_appears_once(self):
        content = self.client.get(reverse("journal")).content.decode()
        tiled = Nutrient.objects.filter(component_of=None).exclude(kind=Nutrient.Kind.ENERGY)
        for nutrient in tiled:
            with self.subTest(code=nutrient.code):
                self.assertEqual(content.count(f'id="tile-{nutrient.code}"'), 1)

    def test_readings_show_salt_lower_bound_and_energy(self):
        sodium = Nutrient.objects.get(code="sodium")
        FoodNutrient.objects.create(food=self.lentils, nutrient=sodium, amount_per_100g=Decimal("800"))
        self.client.post(reverse("journal_add", args=[TODAY]), {"food": self.lentils.pk, "grams": "100"})
        response = self.client.get(reverse("journal"))
        self.assertContains(response, "≈ 2 g salt")
        self.assertContains(response, "tryptophan not counted")
        self.assertContains(response, "Energy need used for B1, B3 and fibre under 18")
        self.assertContains(response, '<abbr title="mg NE (niacin equivalents)">mg NE</abbr>', html=True)

    def test_energy_never_gets_a_tile_or_a_readings_row(self):
        content = self.client.get(reverse("journal")).content.decode()
        self.assertNotIn('id="tile-energy"', content)
        self.assertNotIn("<span class=\"readings__symbol\">En</span>", content)

    def test_energy_eaten_is_a_plain_line_in_kj_and_kcal(self):
        energy = Nutrient.objects.get(code="energy")
        FoodNutrient.objects.create(food=self.lentils, nutrient=energy, amount_per_100g=Decimal("4184"))
        self.client.post(reverse("journal_add", args=[TODAY]), {"food": self.lentils.pk, "grams": "100"})
        response = self.client.get(reverse("journal"))
        self.assertContains(response, "4184 kJ (1000 kcal)")

    def test_macronutrients_have_their_own_table_with_ranges(self):
        response = self.client.get(reverse("journal"))
        self.assertContains(response, "<caption>Macronutrients</caption>", html=True)
        self.assertContains(response, "45–60% of energy")
        self.assertContains(response, "20–35% of energy")

    def test_elements_table_holds_only_minerals_and_vitamins(self):
        content = self.client.get(reverse("journal")).content.decode()
        elements_table = content.split("<caption>Readings</caption>")[1].split("</table>")[0]
        self.assertIn("Iron", elements_table)
        self.assertNotIn("Protein", elements_table)

    def test_vitamin_e_says_ciqual_may_count_other_forms(self):
        vitamin_e = Nutrient.objects.get(code="vitamin_e")
        FoodNutrient.objects.create(food=self.lentils, nutrient=vitamin_e, amount_per_100g=Decimal("0.5"))
        note = "for some foods, CIQUAL&#x27;s value may include other forms of vitamin E"
        self.assertNotContains(self.client.get(reverse("journal")), note)
        self.client.post(reverse("journal_add", args=[TODAY]), {"food": self.lentils.pk, "grams": "100"})
        response = self.client.get(reverse("journal"))
        self.assertContains(response, note)
        self.assertContains(response, "Which vitamin E counts?")

    def test_readings_have_gems_beside_the_lines_they_explain(self):
        response = self.client.get(reverse("journal"))
        self.assertContains(response, "Why two limits for niacin?")
        self.assertContains(response, "Why does folic acid count extra?")
        self.assertContains(response, "Why doesn&#x27;t beta-carotene count?")
        self.assertContains(response, "Why does zinc depend on phytate?")
        self.assertContains(response, "What does safe and adequate mean?")
        self.assertContains(response, "Why does the target assume little sun?")
        self.assertContains(response, "Why is there no target for sugars?")
        # The lower-bound gem appears with the lower-bound line, once something is logged.
        self.assertNotContains(response, "Why is niacin a lower bound?")
        self.client.post(reverse("journal_add", args=[TODAY]), {"food": self.lentils.pk, "grams": "100"})
        self.assertContains(self.client.get(reverse("journal")), "Why is niacin a lower bound?")

    def test_vitamins_are_grouped_by_solubility(self):
        response = self.client.get(reverse("journal"))
        water = [total.nutrient.symbol for total in response.context["water_vitamins"]]
        fat = [total.nutrient.symbol for total in response.context["fat_vitamins"]]
        self.assertEqual(water, ["B1", "B2", "B3", "B5", "B6", "B9", "B12", "C"])
        self.assertEqual(fat, ["A", "D", "E", "K"])
        self.assertContains(response, "Why are the vitamins in two groups?", count=1)

    def test_terms_used_in_many_rows_get_one_gem_below_the_tables(self):
        response = self.client.get(reverse("journal"))
        for question in (
            "What do PRI, AI and RI mean?",
            "What is a safe level of intake?",
            "Why do some targets follow your energy need?",
            "Why don&#x27;t the shares add up to 100%?",
        ):
            with self.subTest(question=question):
                self.assertContains(response, reverse("about_numbers"))
                self.assertContains(response, question, count=1)

    def test_readings_say_why_a_limit_is_missing(self):
        response = self.client.get(reverse("journal"))
        self.assertContains(response, "no adverse effects defined")
        self.assertContains(response, "too little data to set one")
        self.assertContains(response, "EFSA overview of upper limits")

    def test_today_shows_a_tile_per_nutrient(self):
        response = self.client.get(reverse("journal"))
        for code in ("iron", "calcium", "thiamin"):
            self.assertContains(response, f'id="tile-{code}"')

    def test_future_days_do_not_exist(self):
        tomorrow = TODAY + timedelta(days=1)
        self.assertEqual(self.client.get(reverse("journal_day", args=[tomorrow])).status_code, 404)
        response = self.client.post(reverse("journal_add", args=[tomorrow]), {"food": self.lentils.pk, "grams": "100"})
        self.assertEqual(response.status_code, 404)

    def test_search_works_without_javascript(self):
        response = self.client.get(reverse("journal"), {"q": "green lentils"})
        self.assertContains(response, "Lentils, green, cooked")
        self.assertNotContains(response, "Carrot, raw")

    def test_htmx_search_returns_only_the_results(self):
        response = self.client.get(reverse("journal"), {"q": "lentils"}, headers={"HX-Request": "true"})
        self.assertContains(response, "Lentils, green, cooked")
        self.assertNotContains(response, "<html")

    def test_adding_food_without_javascript_redirects_back_to_the_day(self):
        yesterday = TODAY - timedelta(days=1)
        response = self.client.post(
            reverse("journal_add", args=[yesterday]),
            {"food": self.lentils.pk, "grams": "150", "q": "lentils"},
        )
        self.assertRedirects(response, reverse("journal_day", args=[yesterday]) + "?q=lentils")
        log = FoodLog.objects.get()
        self.assertEqual((log.user, log.eaten_on, log.grams), (self.user, yesterday, Decimal("150")))

    def test_adding_food_with_htmx_returns_the_updated_parts(self):
        response = self.htmx_post(reverse("journal_add", args=[TODAY]), {"food": self.lentils.pk, "grams": "200"})
        self.assertContains(response, 'id="day-summary"')
        self.assertContains(response, 'hx-swap-oob="true"')
        self.assertContains(response, "--fill: 41%")
        self.assertNotContains(response, "<html")

    def test_invalid_weight_is_refused(self):
        response = self.htmx_post(reverse("journal_add", args=[TODAY]), {"food": self.lentils.pk, "grams": "0"})
        self.assertContains(response, "status--error")
        self.assertFalse(FoodLog.objects.exists())

    def test_removing_your_own_food(self):
        log = FoodLog.objects.create(user=self.user, food=self.lentils, grams=Decimal("100"))
        self.htmx_post(reverse("journal_remove", args=[log.pk]), {})
        self.assertFalse(FoodLog.objects.exists())

    def test_cannot_remove_someone_elses_food(self):
        someone = HealthUser.objects.create_user("other", "other@example.com", "Graphite-Chalk-26")
        log = FoodLog.objects.create(user=someone, food=self.lentils, grams=Decimal("100"))
        response = self.client.post(reverse("journal_remove", args=[log.pk]))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(FoodLog.objects.filter(pk=log.pk).exists())


class PastDayAgeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        # Turned 18 five days ago: ten days ago, they were 17.
        cls.birthday = TODAY - timedelta(days=5)
        if (cls.birthday.month, cls.birthday.day) == (2, 29):
            cls.birthday -= timedelta(days=1)  # 29 February doesn't exist 18 years earlier
        cls.user = HealthUser.objects.create_user(
            "kiara", "kiara@example.com", "Graphite-Chalk-26",
            date_of_birth=cls.birthday.replace(year=cls.birthday.year - 18), sex="F", activity_level="moderate",
        )
        cls.ten_days_ago = TODAY - timedelta(days=10)

    def protein_target(self, day):
        totals = {total.nutrient.code: total for total in daily_summary(self.user, day)}
        return totals["protein"].target

    def test_protein_target_follows_the_age_on_that_day(self):
        # EFSA: 48 g at 17 for women, 52 g from 18.
        self.assertEqual(self.protein_target(self.ten_days_ago), Decimal("48"))
        self.assertEqual(self.protein_target(TODAY), Decimal("52"))

    def test_energy_need_follows_the_age_on_that_day(self):
        then = EnergyRequirement.objects.breakdown_for(self.user, on=self.ten_days_ago)
        now = EnergyRequirement.objects.breakdown_for(self.user, on=TODAY)
        self.assertNotEqual(then.base, now.base)

    def test_day_page_shows_the_energy_need_for_that_day(self):
        self.client.force_login(self.user)
        then = EnergyRequirement.objects.breakdown_for(self.user, on=self.ten_days_ago)
        response = self.client.get(reverse("journal_day", args=[self.ten_days_ago]))
        self.assertEqual(response.context["energy"], then)


class SupplementSummaryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = HealthUser.objects.create_user(
            "kiara", "kiara@example.com", "Graphite-Chalk-26",
            date_of_birth=birth_date_for_age(34), sex="F", activity_level="moderate",
        )
        cls.lentils = Food.objects.create(ciqual_code=1, name_en="Lentils, green, cooked")

    def product(self, **lines):
        """A product from label lines: nutrient=amount, or form=amount for forms."""
        product = Product.objects.create(name="Test", dose_unit=Product.DoseUnit.TABLET, owner=self.user)
        for code, amount in lines.items():
            form = NutrientForm.objects.filter(code=code).select_related("nutrient").first()
            nutrient = form.nutrient if form else Nutrient.objects.get(code=code)
            ProductIngredient.objects.create(product=product, nutrient=nutrient, form=form, amount_per_unit=amount)
        return product

    def take(self, product, units="1", user=None):
        SupplementLog.objects.create(user=user or self.user, product=product, units=Decimal(units), taken_on=TODAY)

    def eat(self, code, amount_per_100g, grams="100"):
        FoodNutrient.objects.get_or_create(
            food=self.lentils, nutrient=Nutrient.objects.get(code=code),
            defaults={"amount_per_100g": Decimal(amount_per_100g)},
        )
        FoodLog.objects.create(user=self.user, food=self.lentils, grams=Decimal(grams), eaten_on=TODAY)

    def totals(self):
        return {total.nutrient.code: total for total in daily_summary(self.user, TODAY)}

    def test_supplements_add_to_the_total_and_say_how_much(self):
        self.eat("vitamin_d", "2")
        self.take(self.product(vitamin_d="25"), units="2")
        vitamin_d = self.totals()["vitamin_d"]
        self.assertEqual((vitamin_d.amount, vitamin_d.supplement_amount), (Decimal("52"), Decimal("50")))

    def test_a_day_with_only_supplements_is_a_logged_day(self):
        self.take(self.product(vitamin_d="25"))
        self.assertTrue(self.totals()["vitamin_d"].logged)

    def test_folic_acid_counts_1_7_times_toward_the_folate_target(self):
        self.take(self.product(folic_acid="400"))
        self.assertEqual(self.totals()["folate"].amount, Decimal("680"))

    def test_folic_acid_limit_is_checked_in_folic_acid_not_dfe(self):
        # 2 x 400 µg = 800 µg folic acid: under 1000 µg, although it is 1360 µg DFE.
        self.take(self.product(folic_acid="400"), units="2")
        folate = self.totals()["folate"]
        self.assertEqual(folate.limited_amount, Decimal("800"))
        self.assertFalse(folate.is_over_limit)
        self.take(self.product(methylfolate="300"))
        self.assertTrue(self.totals()["folate"].is_over_limit)

    def test_magnesium_limit_counts_supplements_only(self):
        self.eat("magnesium", "400")
        self.assertFalse(self.totals()["magnesium"].is_over_limit)
        self.take(self.product(magnesium="300"))
        magnesium = self.totals()["magnesium"]
        self.assertEqual((magnesium.amount, magnesium.limited_amount), (Decimal("700"), Decimal("300")))
        self.assertEqual(magnesium.status, NutrientTotal.OVER)

    def test_each_niacin_form_has_its_own_limit(self):
        self.take(self.product(nicotinic_acid="20", nicotinamide="20"))
        niacin = self.totals()["niacin"]
        flags = {limit.form.code: over for limit, over in zip(niacin.limits, niacin.over_limits)}
        self.assertEqual(flags, {"nicotinic_acid": True, "nicotinamide": False})
        self.assertEqual(niacin.amount, Decimal("40"))

    def test_preformed_vitamin_a_counts_toward_retinol_beta_carotene_does_not(self):
        self.take(self.product(beta_carotene="3500"))
        vitamin_a = self.totals()["vitamin_a"]
        self.assertEqual(vitamin_a.amount, Decimal("3500"))
        self.assertFalse(vitamin_a.is_over_limit)
        self.take(self.product(preformed_vitamin_a="3500"))
        vitamin_a = self.totals()["vitamin_a"]
        self.assertEqual((vitamin_a.amount, vitamin_a.limited_amount), (Decimal("7000"), Decimal("3500")))
        self.assertTrue(vitamin_a.is_over_limit)

    def test_all_source_limits_count_food_and_supplements(self):
        self.eat("vitamin_d", "60")
        self.assertFalse(self.totals()["vitamin_d"].is_over_limit)
        self.take(self.product(vitamin_d="50"))
        self.assertTrue(self.totals()["vitamin_d"].is_over_limit)

    def test_other_users_supplements_do_not_count(self):
        other = HealthUser.objects.create_user("other", "other@example.com", "Graphite-Chalk-26")
        other_product = Product.objects.create(name="Theirs", dose_unit=Product.DoseUnit.TABLET, owner=other)
        ProductIngredient.objects.create(
            product=other_product, nutrient=Nutrient.objects.get(code="vitamin_d"), amount_per_unit=50,
        )
        self.take(other_product, user=other)
        self.assertEqual(self.totals()["vitamin_d"].amount, Decimal("0"))

    def test_supplement_queries_do_not_grow_with_products(self):
        self.take(self.product(vitamin_d="25"))
        with CaptureQueriesContext(connection) as one:
            daily_summary(self.user, TODAY)
        for code in ("zinc", "iron", "magnesium"):
            self.take(self.product(**{code: "5"}))
        with CaptureQueriesContext(connection) as four:
            daily_summary(self.user, TODAY)
        self.assertEqual(len(four), len(one))

    def test_readings_mark_the_limit_that_is_over_and_name_supplements(self):
        self.take(self.product(nicotinic_acid="20"))
        self.client.force_login(self.user)
        content = self.client.get(reverse("journal")).content.decode()
        row = content.split('<span class="readings__symbol">B3</span>')[1].split("</tr>")[0]
        self.assertIn("of which supplements 20 mg NE", row)
        self.assertEqual(row.count("readings__over"), 1)
        nicotinic, nicotinamide = row.split("nicotinamide")[0], row.split("nicotinamide")[1]
        self.assertIn("readings__over", nicotinic)
        self.assertNotIn("readings__over", nicotinamide)

    def test_supplements_only_and_form_limits_show_the_amount_they_check(self):
        self.take(self.product(folic_acid="400", nicotinamide="50"))
        folate, niacin = self.totals()["folate"], self.totals()["niacin"]
        self.assertEqual(folate.limit_rows[0].checked, Decimal("400"))
        checked = {row.subject: row.checked for row in niacin.limit_rows}
        self.assertEqual(checked, {"nicotinic acid": None, "nicotinamide": Decimal("50")})

    def test_all_source_limits_do_not_repeat_the_total(self):
        self.take(self.product(vitamin_d="25"))
        self.assertIsNone(self.totals()["vitamin_d"].limit_rows[0].checked)

    def test_supplements_only_limits_say_fortified_foods_are_not_counted(self):
        self.take(self.product(magnesium="100"))
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse("journal")), "fortified foods can&#x27;t be told apart")


class SupplementJournalTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = HealthUser.objects.create_user(
            "kiara", "kiara@example.com", "Graphite-Chalk-26",
            date_of_birth=birth_date_for_age(34), sex="F", activity_level="moderate",
        )
        cls.other = HealthUser.objects.create_user(
            "other", "other@example.com", "Graphite-Chalk-26",
            date_of_birth=birth_date_for_age(40), sex="M", activity_level="moderate",
        )
        cls.magnesium = Product.objects.create(name="Magnesium", dose_unit=Product.DoseUnit.TABLET, owner=cls.user)
        cls.vitamin_d = Product.objects.create(name="Vitamin D", dose_unit=Product.DoseUnit.DROP, owner=cls.user)
        cls.theirs = Product.objects.create(name="Theirs", dose_unit=Product.DoseUnit.TABLET, owner=cls.other)

    def setUp(self):
        self.client.force_login(self.user)

    def add(self, product, units="1", day=TODAY, htmx=False):
        headers = {"HX-Request": "true"} if htmx else {}
        url = reverse("journal_add_supplement", args=[day])
        return self.client.post(url, {"product": product.pk, "units": units}, headers=headers)

    def test_day_page_offers_only_the_users_products(self):
        content = self.client.get(reverse("journal")).content.decode()
        self.assertIn("Magnesium (tablet)", content)
        self.assertNotIn("Theirs", content)

    def test_adding_a_supplement_logs_it_for_that_day(self):
        yesterday = TODAY - timedelta(days=1)
        self.add(self.magnesium, units="2", day=yesterday)
        log = SupplementLog.objects.get(user=self.user)
        self.assertEqual((log.product, log.units, log.taken_on), (self.magnesium, Decimal("2"), yesterday))

    def test_pairs_among_the_days_supplements_show_on_the_panel(self):
        multi = Product.objects.create(name="Multi", dose_unit=Product.DoseUnit.TABLET, owner=self.user)
        for code, amount in (("iron", "30"), ("zinc", "10"), ("vitamin_c", "80")):
            ProductIngredient.objects.create(
                product=multi, nutrient=Nutrient.objects.get(code=code), amount_per_unit=Decimal(amount),
            )
        self.assertNotContains(self.client.get(reverse("journal")), "Iron and zinc together?")
        response = self.add(multi, htmx=True)
        self.assertContains(response, "Iron and zinc together?")
        self.assertContains(response, "Vitamin C with iron?")
        self.assertNotContains(response, "Calcium and iron on the same day?")


    def test_adding_with_htmx_updates_the_supplements_section(self):
        response = self.add(self.vitamin_d, units="0.5", htmx=True)
        self.assertContains(response, 'id="day-supplements"')
        self.assertContains(response, "Added 0.5 × Vitamin D.")

    def test_another_users_product_cannot_be_logged(self):
        self.add(self.theirs)
        self.assertFalse(SupplementLog.objects.exists())

    def test_supplements_cannot_be_logged_in_the_future(self):
        response = self.add(self.magnesium, day=TODAY + timedelta(days=1))
        self.assertEqual(response.status_code, 404)

    def test_removing_only_works_on_the_users_own_logs(self):
        theirs = SupplementLog.objects.create(user=self.other, product=self.theirs, units=1)
        response = self.client.post(reverse("journal_remove_supplement", args=[theirs.pk]))
        self.assertEqual(response.status_code, 404)
        mine = SupplementLog.objects.create(user=self.user, product=self.magnesium, units=1)
        self.client.post(reverse("journal_remove_supplement", args=[mine.pk]))
        self.assertFalse(SupplementLog.objects.filter(pk=mine.pk).exists())

    def test_repeat_copies_the_day_before_without_duplicates(self):
        yesterday = TODAY - timedelta(days=1)
        SupplementLog.objects.create(user=self.user, product=self.magnesium, units=2, taken_on=yesterday)
        SupplementLog.objects.create(user=self.user, product=self.vitamin_d, units=3, taken_on=yesterday)
        SupplementLog.objects.create(user=self.user, product=self.magnesium, units=1, taken_on=TODAY)
        SupplementLog.objects.create(user=self.other, product=self.theirs, units=1, taken_on=yesterday)

        self.client.post(reverse("journal_repeat_supplements", args=[TODAY]))

        today = SupplementLog.objects.filter(user=self.user, taken_on=TODAY)
        self.assertEqual(
            sorted((log.product.name, log.units) for log in today),
            [("Magnesium", Decimal("1")), ("Vitamin D", Decimal("3"))],
        )
        self.assertFalse(SupplementLog.objects.filter(user=self.user, product=self.theirs).exists())

    def test_repeat_button_shows_only_when_the_day_before_has_supplements(self):
        self.assertNotContains(self.client.get(reverse("journal")), "Repeat the day before")
        SupplementLog.objects.create(user=self.user, product=self.magnesium, units=1, taken_on=TODAY - timedelta(days=1))
        self.assertContains(self.client.get(reverse("journal")), "Repeat the day before")

    def test_repeat_message_uses_singular_and_plural(self):
        yesterday = TODAY - timedelta(days=1)
        SupplementLog.objects.create(user=self.user, product=self.magnesium, units=1, taken_on=yesterday)
        response = self.client.post(reverse("journal_repeat_supplements", args=[TODAY]), follow=True)
        self.assertContains(response, "Added 1 supplement from the day before.")
        response = self.client.post(reverse("journal_repeat_supplements", args=[TODAY]), follow=True)
        self.assertContains(response, "Everything from the day before is already logged.")


class SearchTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        for code, name in enumerate([
            "Lentil, green, boiled/cooked in water",
            "Pasta, dry, gluten-free (from red lentils), cooked",
            "Carrot, frozen, raw",
            "Carrot, raw",
            "Garden peas and carrots, frozen, raw",
        ], start=1):
            Food.objects.create(ciqual_code=code, name_en=name)

    def names(self, query):
        return [food.name_en for food in search_foods(query)]

    def test_plurals_find_singular_names(self):
        self.assertEqual(stem("lentils"), "lentil")
        self.assertEqual(stem("potatoes"), "potato")
        self.assertEqual(stem("berries"), "berr")
        self.assertEqual(stem("glass"), "glass")
        self.assertIn("Lentil, green, boiled/cooked in water", self.names("lentils cooked"))

    def test_every_word_must_match(self):
        self.assertEqual(self.names("green lentils"), ["Lentil, green, boiled/cooked in water"])

    def test_direct_and_short_names_come_first(self):
        self.assertEqual(self.names("carrot raw")[:2], ["Carrot, raw", "Carrot, frozen, raw"])
        self.assertEqual(self.names("carrot raw")[-1], "Garden peas and carrots, frozen, raw")

    def test_very_short_queries_return_nothing(self):
        self.assertEqual(self.names("c"), [])


def fake_totals(*atomic_numbers):
    return [SimpleNamespace(nutrient=SimpleNamespace(atomic_number=number)) for number in atomic_numbers]


class PeriodicTableTests(SimpleTestCase):

    def test_positions_of_the_tracked_minerals(self):
        expected = {
            11: (3, 1), 12: (3, 2), 15: (3, 15), 19: (4, 1), 20: (4, 2), 25: (4, 7),
            26: (4, 8), 29: (4, 11), 30: (4, 12), 34: (4, 16), 53: (5, 17),
        }
        for number, place in expected.items():
            with self.subTest(number=number):
                self.assertEqual(position(number), place)

    def test_edges_of_the_table(self):
        self.assertEqual(position(1), (1, 1))
        self.assertEqual(position(2), (1, 18))
        self.assertEqual(position(10), (2, 18))
        self.assertEqual(position(54), (5, 18))
        with self.assertRaises(ValueError):
            position(55)

    def test_no_element_in_the_d_block_of_period_3(self):
        self.assertIsNone(element_at(3, 7))
        self.assertEqual(element_at(4, 7), 25)

    def test_only_used_groups_are_columns_with_gaps_between(self):
        table = periodic_table(fake_totals(11, 12, 25, 26, 29, 30, 15, 34, 53))
        self.assertEqual(table.columns, [1, 2, None, 7, 8, None, 11, 12, None, 15, 16, 17])
        self.assertEqual(table.headers[2], "⋯")
        self.assertEqual([row.period for row in table.rows], [3, 4, 5])

    def test_cells_are_tiles_ghosts_blanks_or_gaps(self):
        table = periodic_table(fake_totals(11, 12, 25, 26, 29, 30, 15, 34, 53))
        period_3 = [cell.kind for cell in table.rows[0].cells]
        self.assertEqual(period_3, ["tile", "tile", "gap", "blank", "blank", "gap", "blank", "blank", "gap", "tile", "ghost", "ghost"])
        chlorine = table.rows[0].cells[-1]
        self.assertEqual((chlorine.symbol, chlorine.number), ("Cl", 17))

    def test_a_new_mineral_finds_its_place(self):
        with_fluorine = periodic_table(fake_totals(9, 11))
        self.assertEqual(with_fluorine.columns, [1, None, 17])
        self.assertEqual([row.period for row in with_fluorine.rows], [2, 3])
        self.assertEqual(with_fluorine.rows[0].cells[-1].kind, "tile")

    def test_no_minerals_means_an_empty_table(self):
        self.assertEqual(periodic_table([]).rows, [])

    def test_grid_columns_has_a_track_per_column(self):
        table = periodic_table(fake_totals(11, 12, 25))
        self.assertEqual(table.grid_columns, "var(--period-col) var(--tile-size) var(--tile-size) var(--gap-col) var(--tile-size)")


class AmountFilterTests(SimpleTestCase):

    def test_rounds_by_size_and_drops_trailing_zeros(self):
        cases = {
            "516.05": "516", "99.96": "100", "13.92": "13.9", "9.30": "9.3",
            "0.87": "0.87", "0.05": "0.05", "2000.000": "2000", "0": "0",
        }
        for raw, shown in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(amount(Decimal(raw)), shown)

    def test_nothing_stays_nothing(self):
        self.assertEqual(amount(None), "")

class SupplementInteractionTests(SimpleTestCase):

    def ids(self, **amounts):
        totals = [
            SimpleNamespace(nutrient=SimpleNamespace(code=code), supplement_amount=Decimal(amount))
            for code, amount in amounts.items()
        ]
        return [pair["id"] for pair in supplement_interactions(totals)]

    def test_a_pair_needs_both_nutrients_from_supplements(self):
        self.assertEqual(self.ids(calcium="500"), [])
        self.assertEqual(self.ids(calcium="500", iron="0"), [])
        self.assertEqual(self.ids(calcium="500", iron="14"), ["pair-calcium-iron"])

    def test_iron_and_zinc_only_from_25_mg_of_iron(self):
        self.assertNotIn("pair-iron-zinc", self.ids(iron="24.9", zinc="10"))
        self.assertIn("pair-iron-zinc", self.ids(iron="25", zinc="10"))

    def test_competing_pairs_come_before_helping_pairs(self):
        self.assertEqual(
            self.ids(vitamin_c="80", iron="30", zinc="10"),
            ["pair-iron-zinc", "pair-vitamin_c-iron"],
        )


class SupplementInteractionDataTests(TestCase):

    def test_every_pair_names_two_real_nutrients(self):
        codes = set(Nutrient.objects.values_list("code", flat=True))
        for pair in SUPPLEMENT_INTERACTIONS:
            with self.subTest(pair=pair["id"]):
                self.assertEqual(len(set(pair["nutrients"])), 2)
                self.assertLessEqual(set(pair["nutrients"]), codes)
                self.assertLessEqual(set(pair["min_amounts"]), set(pair["nutrients"]))
                self.assertIn(pair["kind"], (COMPETES, HELPS))

    def test_every_pair_is_complete_and_sourced(self):
        for pair in SUPPLEMENT_INTERACTIONS:
            with self.subTest(pair=pair["id"]):
                for key in ("question", "text", "source", "url"):
                    self.assertTrue(pair.get(key), f"missing '{key}'")
                self.assertTrue(pair["url"].startswith("https://"))