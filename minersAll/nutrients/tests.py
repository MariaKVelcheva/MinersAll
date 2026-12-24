from datetime import date
from decimal import Decimal
from itertools import count

from django.db import IntegrityError, transaction
from django.test import TestCase

from minersAll.accounts.models import Condition, HealthUser
from minersAll.nutrients.models import (
    EnergyRequirement,
    Nutrient,
    NutrientRequirement,
    Source,
    UpperLimit, IntakeRange, NutrientForm, EnergyIncrement,
)
from minersAll.nutrients.querysets import ENERGY_GAP_ACTIVITY, ENERGY_GAP_AGE

_usernames = count(1)


def birth_date_for_age(age):
    today = date.today()
    return date(today.year - age, today.month, 1)


def make_user(age=34, sex="F", activity_level="moderate", conditions=()):
    number = next(_usernames)
    user = HealthUser.objects.create(
        username=f"user{number}",
        email=f"user{number}@example.com",
        date_of_birth=birth_date_for_age(age) if age is not None else None,
        sex=sex,
        activity_level=activity_level,
    )
    user.conditions.set(Condition.objects.filter(code__in=conditions))
    return user


class LookupLogicTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        source = Source.objects.create(title="Test source", year=2026, url="https://example.com")
        pregnant = Condition.objects.get(code=Condition.PREGNANT)
        breastfeeding = Condition.objects.get(code=Condition.BREASTFEEDING)
        postmenopausal = Condition.objects.get(code=Condition.POSTMENOPAUSAL)

        cls.testium = Nutrient.objects.create(
            code="testium", name="Testium", symbol="Ts", kind="mineral", unit="mg",
        )
        cls.joulium = Nutrient.objects.create(
            code="joulium", name="Joulium", symbol="Jl", kind="vitamin", unit="mg",
        )

        def requirement(amount, sex="", age_min=18, age_max=None, condition=None, nutrient=None, basis="per_day"):
            NutrientRequirement.objects.create(
                nutrient=nutrient or cls.testium,
                sex=sex,
                age_min=age_min,
                age_max=age_max,
                condition=condition,
                value_type="pri",
                basis=basis,
                amount=Decimal(amount),
                source=source,
            )

        requirement("9", age_min=15, age_max=17)
        requirement("10", sex="M")
        requirement("12", sex="F")
        requirement("8", sex="F", condition=postmenopausal)
        requirement("14", sex="F", condition=pregnant)
        requirement("15", sex="F", condition=breastfeeding)
        requirement("0.1", nutrient=cls.joulium, basis="per_mj")

        def limit(amount, condition=None):
            UpperLimit.objects.create(
                nutrient=cls.testium,
                age_min=18,
                condition=condition,
                amount=Decimal(amount),
                source=source,
            )

        limit("100")
        limit("50", condition=pregnant)
        limit("60", condition=breastfeeding)

        EnergyRequirement.objects.all().delete()
        EnergyRequirement.objects.create(
            sex="F", age_min=30, age_max=39, pal=Decimal("1.6"), mj_per_day=Decimal("8.0"), source=source,
        )

    def requirement_for(self, user, nutrient=None):
        return NutrientRequirement.objects.for_user(user, nutrient or self.testium)

    def test_woman_gets_the_female_row(self):
        self.assertEqual(self.requirement_for(make_user(sex="F")).amount, Decimal("12"))

    def test_man_gets_the_male_row(self):
        self.assertEqual(self.requirement_for(make_user(sex="M")).amount, Decimal("10"))

    def test_age_max_is_inclusive(self):
        self.assertEqual(self.requirement_for(make_user(age=17)).amount, Decimal("9"))
        self.assertEqual(self.requirement_for(make_user(age=18)).amount, Decimal("12"))

    def test_condition_row_replaces_general_row_even_when_lower(self):
        user = make_user(age=60, conditions=[Condition.POSTMENOPAUSAL])
        self.assertEqual(self.requirement_for(user).amount, Decimal("8"))

    def test_condition_without_its_own_row_falls_back_to_general_row(self):
        user = make_user(age=60, conditions=[Condition.POSTMENOPAUSAL])
        limit = UpperLimit.objects.for_user(user, self.testium)
        self.assertEqual(limit.amount, Decimal("100"))

    def test_two_matching_conditions_give_the_higher_target(self):
        user = make_user(conditions=[Condition.PREGNANT, Condition.BREASTFEEDING])
        self.assertEqual(self.requirement_for(user).amount, Decimal("15"))

    def test_two_matching_conditions_give_the_lower_limit(self):
        user = make_user(conditions=[Condition.PREGNANT, Condition.BREASTFEEDING])
        limit = UpperLimit.objects.for_user(user, self.testium)
        self.assertEqual(limit.amount, Decimal("50"))

    def test_incomplete_profile_gets_no_requirement(self):
        self.assertIsNone(self.requirement_for(make_user(age=None)))

    def test_per_mj_amount_is_multiplied_by_energy_need(self):
        user = make_user(age=34, sex="F", activity_level="moderate")
        requirement = self.requirement_for(user, self.joulium)
        self.assertEqual(requirement.daily_amount(user), Decimal("0.80"))

    def test_per_mj_amount_is_none_without_an_energy_row(self):
        user = make_user(age=34, sex="F", activity_level="very_active")
        requirement = self.requirement_for(user, self.joulium)
        self.assertIsNone(requirement.daily_amount(user))

    def test_all_nutrients_at_once_agree_with_one_at_a_time(self):
        users = [
            make_user(sex="F"),
            make_user(sex="M"),
            make_user(age=17),
            make_user(age=60, conditions=[Condition.POSTMENOPAUSAL]),
            make_user(conditions=[Condition.PREGNANT, Condition.BREASTFEEDING]),
        ]
        for user in users:
            requirements = NutrientRequirement.objects.by_nutrient_for_user(user)
            limits = UpperLimit.objects.by_nutrient_for_user(user)
            for nutrient in (self.testium, self.joulium):
                with self.subTest(user=user.username, nutrient=nutrient.code):
                    self.assertEqual(
                        requirements.get(nutrient.id),
                        NutrientRequirement.objects.for_user(user, nutrient),
                    )
                    self.assertEqual(
                        limits.get(nutrient.id),
                        UpperLimit.objects.for_user(user, nutrient),
                    )

    def test_incomplete_profile_gets_no_rows_at_all(self):
        self.assertEqual(NutrientRequirement.objects.by_nutrient_for_user(make_user(age=None)), {})

    def test_amount_for_energy_uses_the_given_energy(self):
        user = make_user()
        requirement = self.requirement_for(user, self.joulium)
        self.assertEqual(requirement.amount_for_energy(Decimal("10")), Decimal("1.00"))
        self.assertIsNone(requirement.amount_for_energy(None))

    def test_amount_for_energy_ignores_energy_for_per_day_rows(self):
        requirement = self.requirement_for(make_user())
        self.assertEqual(requirement.amount_for_energy(None), Decimal("12"))


class SeedDataTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.iron = Nutrient.objects.get(code="iron")
        cls.calcium = Nutrient.objects.get(code="calcium")
        cls.thiamin = Nutrient.objects.get(code="thiamin")
        cls.zinc = Nutrient.objects.get(code="zinc")
        cls.magnesium = Nutrient.objects.get(code="magnesium")
        cls.potassium = Nutrient.objects.get(code="potassium")
        cls.phosphorus = Nutrient.objects.get(code="phosphorus")
        cls.copper = Nutrient.objects.get(code="copper")
        cls.selenium = Nutrient.objects.get(code="selenium")
        cls.iodine = Nutrient.objects.get(code="iodine")
        cls.sodium = Nutrient.objects.get(code="sodium")
        cls.manganese = Nutrient.objects.get(code="manganese")
        cls.vitamin_c = Nutrient.objects.get(code="vitamin_c")
        cls.riboflavin = Nutrient.objects.get(code="riboflavin")
        cls.vitamin_b6 = Nutrient.objects.get(code="vitamin_b6")
        cls.vitamin_b12 = Nutrient.objects.get(code="vitamin_b12")
        cls.vitamin_e = Nutrient.objects.get(code="vitamin_e")
        cls.niacin = Nutrient.objects.get(code="niacin")
        cls.folate = Nutrient.objects.get(code="folate")
        cls.vitamin_a = Nutrient.objects.get(code="vitamin_a")
        cls.vitamin_k = Nutrient.objects.get(code="vitamin_k")
        cls.pantothenic_acid = Nutrient.objects.get(code="pantothenic_acid")
        cls.vitamin_d = Nutrient.objects.get(code="vitamin_d")

    def amount(self, user, nutrient):
        return NutrientRequirement.objects.for_user(user, nutrient).amount

    def test_iron_for_women_depends_on_menopause(self):
        self.assertEqual(self.amount(make_user(age=34), self.iron), Decimal("16"))
        postmenopausal = make_user(age=66, conditions=[Condition.POSTMENOPAUSAL])
        self.assertEqual(self.amount(postmenopausal, self.iron), Decimal("11"))

    def test_iron_for_teenage_girls(self):
        self.assertEqual(self.amount(make_user(age=16), self.iron), Decimal("13"))

    def test_iron_limit_is_a_safe_level_not_a_ul(self):
        limit = UpperLimit.objects.for_user(make_user(), self.iron)
        self.assertEqual(limit.amount, Decimal("40"))
        self.assertEqual(limit.limit_type, UpperLimit.LimitType.SAFE)

    def test_calcium_changes_at_25(self):
        self.assertEqual(self.amount(make_user(age=24), self.calcium), Decimal("1000"))
        self.assertEqual(self.amount(make_user(age=25), self.calcium), Decimal("950"))

    def test_no_calcium_limit_for_teenagers(self):
        self.assertIsNone(UpperLimit.objects.for_user(make_user(age=16), self.calcium))

    def test_thiamin_follows_energy_need(self):
        user = make_user(age=34, sex="F", activity_level="moderate")
        requirement = NutrientRequirement.objects.for_user(user, self.thiamin)
        self.assertEqual(requirement.daily_amount(user), Decimal("0.87"))

    def test_thiamin_has_no_target_where_efsa_has_no_energy_value(self):
        very_active_teen = make_user(age=16, activity_level="very_active")
        over_79 = make_user(age=85, sex="M")
        for user in (very_active_teen, over_79):
            with self.subTest(user=user.username):
                requirement = NutrientRequirement.objects.for_user(user, self.thiamin)
                self.assertIsNone(requirement.daily_amount(user))

    def test_pregnancy_and_breastfeeding_add_energy(self):
        base = EnergyRequirement.objects.mj_for_user(make_user(age=34, sex="F", activity_level="moderate"))
        for condition in (Condition.PREGNANT, Condition.BREASTFEEDING):
            with self.subTest(condition=condition):
                user = make_user(age=34, sex="F", activity_level="moderate", conditions=[condition])
                self.assertEqual(EnergyRequirement.objects.mj_for_user(user), base + Decimal("2.1"))

    def test_two_energy_increments_are_not_added_together(self):
        base = EnergyRequirement.objects.mj_for_user(make_user(age=34, sex="F", activity_level="moderate"))
        both = make_user(
            age=34, sex="F", activity_level="moderate",
            conditions=[Condition.PREGNANT, Condition.BREASTFEEDING],
        )
        self.assertEqual(EnergyRequirement.objects.mj_for_user(both), base + Decimal("2.1"))

    def test_menopause_adds_no_energy(self):
        user = make_user(age=60, sex="F", activity_level="moderate")
        postmenopausal = make_user(age=60, sex="F", activity_level="moderate", conditions=[Condition.POSTMENOPAUSAL])
        self.assertEqual(
            EnergyRequirement.objects.mj_for_user(postmenopausal),
            EnergyRequirement.objects.mj_for_user(user),
        )

    def test_per_mj_targets_rise_in_pregnancy(self):
        pregnant = make_user(age=34, sex="F", activity_level="moderate", conditions=[Condition.PREGNANT])
        requirement = NutrientRequirement.objects.for_user(pregnant, self.thiamin)
        self.assertEqual(requirement.daily_amount(pregnant), Decimal("1.08"))

    def test_an_increment_does_not_invent_a_missing_energy_value(self):
        very_active_pregnant_teen = make_user(age=17, activity_level="very_active", conditions=[Condition.PREGNANT])
        self.assertIsNone(EnergyRequirement.objects.mj_for_user(very_active_pregnant_teen))

    def test_personal_extra_energy_is_added_in_mj(self):
        user = make_user(age=34, sex="F", activity_level="moderate")
        base = EnergyRequirement.objects.mj_for_user(user)
        user.extra_energy_kcal = 500
        self.assertEqual(EnergyRequirement.objects.mj_for_user(user), base + Decimal("2.09"))

    def test_energy_breakdown_keeps_each_part_separate(self):
        user = make_user(age=34, sex="F", activity_level="moderate", conditions=[Condition.PREGNANT])
        user.extra_energy_kcal = 1000
        breakdown = EnergyRequirement.objects.breakdown_for(user)
        self.assertEqual(breakdown.condition, Decimal("2.1"))
        self.assertEqual(breakdown.personal, Decimal("4.18"))
        self.assertEqual(breakdown.total, breakdown.base + Decimal("2.1") + Decimal("4.18"))
        self.assertEqual(EnergyRequirement.objects.mj_for_user(user), breakdown.total)

    def test_energy_breakdown_names_the_condition(self):
        pregnant = make_user(age=34, sex="F", activity_level="moderate", conditions=[Condition.PREGNANT])
        self.assertEqual(EnergyRequirement.objects.breakdown_for(pregnant).condition_name, "Pregnant")
        self.assertEqual(EnergyRequirement.objects.breakdown_for(make_user()).condition_name, "")

    def test_short_and_base_units(self):
        niacin = Nutrient.objects.get(code="niacin")
        self.assertEqual((niacin.short_unit, niacin.base_unit), ("mg NE", "mg"))
        self.assertEqual((self.iron.short_unit, self.iron.base_unit), ("mg", "mg"))

    def test_energy_gap_tells_age_from_activity(self):
        self.assertEqual(EnergyRequirement.objects.gap_for(make_user(age=85)), ENERGY_GAP_AGE)
        self.assertEqual(
            EnergyRequirement.objects.gap_for(make_user(age=16, activity_level="very_active")),
            ENERGY_GAP_ACTIVITY,
        )
        self.assertIsNone(EnergyRequirement.objects.gap_for(make_user()))

    def test_extra_energy_does_not_invent_a_missing_energy_value(self):
        very_active_teen = make_user(age=16, activity_level="very_active")
        very_active_teen.extra_energy_kcal = 500
        self.assertIsNone(EnergyRequirement.objects.breakdown_for(very_active_teen))
        self.assertIsNone(EnergyRequirement.objects.mj_for_user(very_active_teen))

    def test_zinc_for_adults_uses_the_600_mg_phytate_level(self):
        self.assertEqual(self.amount(make_user(sex="F"), self.zinc), Decimal("9.3"))
        self.assertEqual(self.amount(make_user(sex="M"), self.zinc), Decimal("11.7"))

    def test_zinc_for_teenagers(self):
        self.assertEqual(self.amount(make_user(age=16, sex="F"), self.zinc), Decimal("11.9"))
        self.assertEqual(self.amount(make_user(age=16, sex="M"), self.zinc), Decimal("14.2"))

    def test_zinc_rises_in_pregnancy_and_breastfeeding(self):
        pregnant = make_user(conditions=[Condition.PREGNANT])
        breastfeeding = make_user(conditions=[Condition.BREASTFEEDING])
        self.assertEqual(self.amount(pregnant, self.zinc), Decimal("10.9"))
        self.assertEqual(self.amount(breastfeeding, self.zinc), Decimal("12.2"))

    def test_zinc_does_not_change_after_menopause(self):
        postmenopausal = make_user(age=60, conditions=[Condition.POSTMENOPAUSAL])
        self.assertEqual(self.amount(postmenopausal, self.zinc), Decimal("9.3"))

    def test_zinc_limit_is_lower_for_teenagers(self):
        self.assertEqual(UpperLimit.objects.for_user(make_user(age=16), self.zinc).amount, Decimal("22"))
        self.assertEqual(UpperLimit.objects.for_user(make_user(), self.zinc).amount, Decimal("25"))

    def test_zinc_limit_is_the_same_in_pregnancy(self):
        pregnant = make_user(conditions=[Condition.PREGNANT])
        self.assertEqual(UpperLimit.objects.for_user(pregnant, self.zinc).amount, Decimal("25"))

    def test_magnesium_targets_are_adequate_intakes(self):
        requirement = NutrientRequirement.objects.for_user(make_user(sex="F"), self.magnesium)
        self.assertEqual(requirement.amount, Decimal("300"))
        self.assertEqual(requirement.value_type, NutrientRequirement.ValueType.AI)
        self.assertEqual(self.amount(make_user(sex="M"), self.magnesium), Decimal("350"))

    def test_magnesium_for_teenagers(self):
        self.assertEqual(self.amount(make_user(age=16, sex="F"), self.magnesium), Decimal("250"))
        self.assertEqual(self.amount(make_user(age=16, sex="M"), self.magnesium), Decimal("300"))

    def test_magnesium_is_the_same_in_pregnancy(self):
        pregnant = make_user(conditions=[Condition.PREGNANT])
        self.assertEqual(self.amount(pregnant, self.magnesium), Decimal("300"))

    def test_magnesium_limit_only_covers_added_magnesium(self):
        limit = UpperLimit.objects.for_user(make_user(age=16), self.magnesium)
        self.assertEqual(limit.amount, Decimal("250"))
        self.assertEqual(limit.applies_to, UpperLimit.AppliesTo.ADDED)

    def test_potassium_is_the_same_for_everyone_from_15(self):
        for user in (make_user(age=16, sex="F"), make_user(sex="M"), make_user(conditions=[Condition.PREGNANT])):
            with self.subTest(user=user.username):
                self.assertEqual(self.amount(user, self.potassium), Decimal("3500"))

    def test_potassium_rises_when_breastfeeding(self):
        breastfeeding = make_user(conditions=[Condition.BREASTFEEDING])
        self.assertEqual(self.amount(breastfeeding, self.potassium), Decimal("4000"))

    def test_potassium_has_no_upper_limit(self):
        self.assertIsNone(UpperLimit.objects.for_user(make_user(), self.potassium))

    def test_phosphorus_is_higher_for_teenagers_than_adults(self):
        self.assertEqual(self.amount(make_user(age=16, sex="M"), self.phosphorus), Decimal("640"))
        self.assertEqual(self.amount(make_user(sex="F"), self.phosphorus), Decimal("550"))

    def test_phosphorus_is_the_same_in_pregnancy_and_breastfeeding(self):
        for condition in (Condition.PREGNANT, Condition.BREASTFEEDING):
            with self.subTest(condition=condition):
                self.assertEqual(self.amount(make_user(conditions=[condition]), self.phosphorus), Decimal("550"))

    def test_phosphorus_has_no_upper_limit(self):
        self.assertIsNone(UpperLimit.objects.for_user(make_user(), self.phosphorus))

    def test_copper_targets(self):
        self.assertEqual(self.amount(make_user(sex="F"), self.copper), Decimal("1.3"))
        self.assertEqual(self.amount(make_user(sex="M"), self.copper), Decimal("1.6"))
        self.assertEqual(self.amount(make_user(age=16, sex="F"), self.copper), Decimal("1.1"))
        self.assertEqual(self.amount(make_user(age=16, sex="M"), self.copper), Decimal("1.3"))

    def test_copper_rises_in_pregnancy_and_breastfeeding(self):
        for condition in (Condition.PREGNANT, Condition.BREASTFEEDING):
            with self.subTest(condition=condition):
                self.assertEqual(self.amount(make_user(conditions=[condition]), self.copper), Decimal("1.5"))

    def test_copper_adult_limit_also_covers_pregnancy(self):
        self.assertEqual(UpperLimit.objects.for_user(make_user(age=16), self.copper).amount, Decimal("4"))
        pregnant = make_user(conditions=[Condition.PREGNANT])
        self.assertEqual(UpperLimit.objects.for_user(pregnant, self.copper).amount, Decimal("5"))

    def test_selenium_targets(self):
        for user in (make_user(age=16, sex="M"), make_user(sex="F"), make_user(conditions=[Condition.PREGNANT])):
            with self.subTest(user=user.username):
                self.assertEqual(self.amount(user, self.selenium), Decimal("70"))
        breastfeeding = make_user(conditions=[Condition.BREASTFEEDING])
        self.assertEqual(self.amount(breastfeeding, self.selenium), Decimal("85"))

    def test_selenium_limits(self):
        self.assertEqual(UpperLimit.objects.for_user(make_user(age=16), self.selenium).amount, Decimal("230"))
        self.assertEqual(UpperLimit.objects.for_user(make_user(), self.selenium).amount, Decimal("255"))

    def test_iodine_targets(self):
        self.assertEqual(self.amount(make_user(age=16, sex="F"), self.iodine), Decimal("130"))
        self.assertEqual(self.amount(make_user(sex="M"), self.iodine), Decimal("150"))
        for condition in (Condition.PREGNANT, Condition.BREASTFEEDING):
            with self.subTest(condition=condition):
                self.assertEqual(self.amount(make_user(conditions=[condition]), self.iodine), Decimal("200"))

    def test_iodine_limits(self):
        self.assertEqual(UpperLimit.objects.for_user(make_user(age=16), self.iodine).amount, Decimal("500"))
        pregnant = make_user(conditions=[Condition.PREGNANT])
        self.assertEqual(UpperLimit.objects.for_user(pregnant, self.iodine).amount, Decimal("600"))

    def test_sodium_target_and_limit_are_the_same_safe_and_adequate_intake(self):
        for user in (make_user(age=16, sex="F"), make_user(sex="M"), make_user(conditions=[Condition.BREASTFEEDING])):
            with self.subTest(user=user.username):
                requirement = NutrientRequirement.objects.for_user(user, self.sodium)
                limit = UpperLimit.objects.for_user(user, self.sodium)
                self.assertEqual(requirement.amount, Decimal("2000"))
                self.assertEqual(requirement.value_type, NutrientRequirement.ValueType.SAFE_AND_ADEQUATE)
                self.assertEqual(limit.amount, Decimal("2000"))
                self.assertEqual(limit.limit_type, UpperLimit.LimitType.SAFE_AND_ADEQUATE)

    def test_manganese_target(self):
        for user in (make_user(age=16, sex="M"), make_user(sex="F"), make_user(conditions=[Condition.PREGNANT])):
            with self.subTest(user=user.username):
                self.assertEqual(self.amount(user, self.manganese), Decimal("3"))

    def test_manganese_limit_is_a_safe_level(self):
        limit = UpperLimit.objects.for_user(make_user(), self.manganese)
        self.assertEqual(limit.amount, Decimal("8"))
        self.assertEqual(limit.limit_type, UpperLimit.LimitType.SAFE)
        self.assertEqual(UpperLimit.objects.for_user(make_user(age=16), self.manganese).amount, Decimal("7"))

    def limit(self, user, nutrient):
        row = UpperLimit.objects.for_user(user, nutrient)
        return row.amount if row else None

    def test_vitamin_c(self):
        self.assertEqual(self.amount(make_user(age=16, sex="F"), self.vitamin_c), Decimal("90"))
        self.assertEqual(self.amount(make_user(sex="M"), self.vitamin_c), Decimal("110"))
        self.assertEqual(self.amount(make_user(conditions=[Condition.PREGNANT]), self.vitamin_c), Decimal("105"))
        self.assertEqual(self.amount(make_user(conditions=[Condition.BREASTFEEDING]), self.vitamin_c), Decimal("155"))
        self.assertIsNone(self.limit(make_user(), self.vitamin_c))

    def test_riboflavin(self):
        self.assertEqual(self.amount(make_user(age=16, sex="M"), self.riboflavin), Decimal("1.6"))
        self.assertEqual(self.amount(make_user(conditions=[Condition.PREGNANT]), self.riboflavin), Decimal("1.9"))
        self.assertEqual(self.amount(make_user(conditions=[Condition.BREASTFEEDING]), self.riboflavin), Decimal("2.0"))
        self.assertIsNone(self.limit(make_user(), self.riboflavin))

    def test_vitamin_b6(self):
        self.assertEqual(self.amount(make_user(age=16, sex="M"), self.vitamin_b6), Decimal("1.7"))
        self.assertEqual(self.amount(make_user(sex="F"), self.vitamin_b6), Decimal("1.6"))
        self.assertEqual(self.amount(make_user(conditions=[Condition.PREGNANT]), self.vitamin_b6), Decimal("1.8"))
        self.assertEqual(self.amount(make_user(conditions=[Condition.BREASTFEEDING]), self.vitamin_b6), Decimal("1.7"))
        self.assertEqual(self.limit(make_user(age=16), self.vitamin_b6), Decimal("10.7"))
        self.assertEqual(self.limit(make_user(conditions=[Condition.PREGNANT]), self.vitamin_b6), Decimal("12"))

    def test_vitamin_b12(self):
        self.assertEqual(self.amount(make_user(age=16, sex="F"), self.vitamin_b12), Decimal("4"))
        self.assertEqual(self.amount(make_user(conditions=[Condition.PREGNANT]), self.vitamin_b12), Decimal("4.5"))
        self.assertEqual(self.amount(make_user(conditions=[Condition.BREASTFEEDING]), self.vitamin_b12), Decimal("5"))
        self.assertIsNone(self.limit(make_user(), self.vitamin_b12))

    def test_vitamin_e(self):
        self.assertEqual(self.amount(make_user(age=16, sex="M"), self.vitamin_e), Decimal("13"))
        self.assertEqual(self.amount(make_user(conditions=[Condition.BREASTFEEDING]), self.vitamin_e), Decimal("11"))
        self.assertEqual(self.limit(make_user(age=16), self.vitamin_e), Decimal("260"))
        self.assertEqual(self.limit(make_user(), self.vitamin_e), Decimal("300"))
        self.assertEqual(UpperLimit.objects.for_user(make_user(), self.vitamin_e).source.year, 2024)

    def test_niacin_is_per_mj_of_energy(self):
        user = make_user(sex="F")
        requirement = NutrientRequirement.objects.for_user(user, self.niacin)
        self.assertEqual(requirement.amount, Decimal("1.6"))
        self.assertEqual(requirement.basis, NutrientRequirement.Basis.PER_MJ)
        energy = EnergyRequirement.objects.mj_for_user(user)
        self.assertEqual(requirement.daily_amount(user), (Decimal("1.6") * energy).quantize(Decimal("0.01")))

    def test_niacin_limits_cover_one_form_each(self):
        limits = UpperLimit.objects.filter(nutrient=self.niacin, age_min=18)
        self.assertEqual(
            {(limit.form_note, limit.amount) for limit in limits},
            {("nicotinic acid", Decimal("10")), ("nicotinamide", Decimal("900"))},
        )
        self.assertTrue(all(limit.applies_to == UpperLimit.AppliesTo.FORM for limit in limits))
        self.assertEqual(self.limit(make_user(), self.niacin), Decimal("10"))

    def test_folate_targets(self):
        for user in (make_user(age=16, sex="M"), make_user(sex="F"), make_user(age=60, conditions=[Condition.POSTMENOPAUSAL])):
            with self.subTest(user=user.username):
                self.assertEqual(self.amount(user, self.folate), Decimal("330"))
        pregnant = NutrientRequirement.objects.for_user(make_user(conditions=[Condition.PREGNANT]), self.folate)
        self.assertEqual(pregnant.amount, Decimal("600"))
        self.assertEqual(pregnant.value_type, NutrientRequirement.ValueType.AI)
        self.assertEqual(self.amount(make_user(conditions=[Condition.BREASTFEEDING]), self.folate), Decimal("500"))

    def test_folate_limit_only_covers_added_forms(self):
        limit = UpperLimit.objects.for_user(make_user(), self.folate)
        self.assertEqual(limit.amount, Decimal("1000"))
        self.assertEqual(limit.applies_to, UpperLimit.AppliesTo.ADDED)
        self.assertEqual(self.limit(make_user(age=16), self.folate), Decimal("800"))

    def test_vitamin_a_targets(self):
        self.assertEqual(self.amount(make_user(age=16, sex="M"), self.vitamin_a), Decimal("750"))
        self.assertEqual(self.amount(make_user(sex="F"), self.vitamin_a), Decimal("650"))
        self.assertEqual(self.amount(make_user(conditions=[Condition.PREGNANT]), self.vitamin_a), Decimal("700"))
        self.assertEqual(self.amount(make_user(conditions=[Condition.BREASTFEEDING]), self.vitamin_a), Decimal("1300"))

    def test_vitamin_a_limit_is_measured_on_retinol(self):
        limit = UpperLimit.objects.for_user(make_user(), self.vitamin_a)
        self.assertEqual(limit.amount, Decimal("3000"))
        self.assertEqual(limit.measured_on.code, "retinol")
        self.assertEqual(limit.measured_on.component_of, self.vitamin_a)
        self.assertEqual(self.limit(make_user(age=16), self.vitamin_a), Decimal("2600"))

    def test_vitamin_a_limit_is_the_same_after_menopause_and_in_pregnancy(self):
        for condition in (Condition.POSTMENOPAUSAL, Condition.PREGNANT):
            with self.subTest(condition=condition):
                user = make_user(age=55, conditions=[condition])
                self.assertEqual(self.limit(user, self.vitamin_a), Decimal("3000"))

    def test_vitamin_k(self):
        self.assertEqual(self.amount(make_user(age=16, sex="F"), self.vitamin_k), Decimal("65"))
        for user in (make_user(sex="M"), make_user(conditions=[Condition.BREASTFEEDING])):
            with self.subTest(user=user.username):
                self.assertEqual(self.amount(user, self.vitamin_k), Decimal("70"))
        self.assertIsNone(self.limit(make_user(), self.vitamin_k))

    def test_pantothenic_acid(self):
        for user in (make_user(age=16, sex="M"), make_user(sex="F"), make_user(conditions=[Condition.PREGNANT])):
            with self.subTest(user=user.username):
                self.assertEqual(self.amount(user, self.pantothenic_acid), Decimal("5"))
        breastfeeding = make_user(conditions=[Condition.BREASTFEEDING])
        self.assertEqual(self.amount(breastfeeding, self.pantothenic_acid), Decimal("7"))
        self.assertIsNone(self.limit(make_user(), self.pantothenic_acid))

    def test_vitamin_d_is_the_same_for_everyone_from_11(self):
        users = (
            make_user(age=16, sex="M"),
            make_user(sex="F"),
            make_user(conditions=[Condition.PREGNANT]),
            make_user(conditions=[Condition.BREASTFEEDING]),
        )
        for user in users:
            with self.subTest(user=user.username):
                self.assertEqual(self.amount(user, self.vitamin_d), Decimal("15"))
                self.assertEqual(self.limit(user, self.vitamin_d), Decimal("100"))


class IntakeRangeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.source = Source.objects.create(title="Test source", year=2026, url="https://example.com")
        cls.carbs = Nutrient.objects.create(
            code="test_carbs", name="Test carbs", symbol="Cb", kind="macro", unit="g",
        )

    def make_range(self, min_percent, max_percent, age_min=18, age_max=None, sex=""):
        return IntakeRange.objects.create(
            nutrient=self.carbs,
            sex=sex,
            age_min=age_min,
            age_max=age_max,
            min_percent=min_percent,
            max_percent=max_percent,
            source=self.source,
        )

    def test_minimum_must_be_below_maximum(self):
        for low, high in ((60, 45), (50, 50)):
            with self.subTest(low=low, high=high), self.assertRaises(IntegrityError), transaction.atomic():
                self.make_range(low, high)

    def test_maximum_cannot_go_over_100_percent(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make_range(45, 101)

    def test_age_range_rule_applies_too(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make_range(45, 60, age_min=18, age_max=15)

    def test_found_by_age_and_sex_like_other_reference_values(self):
        teen = self.make_range(40, 55, age_min=15, age_max=17)
        adult = self.make_range(45, 60)
        ranges = IntakeRange.objects.filter(nutrient=self.carbs)
        self.assertEqual(list(ranges.for_age_and_sex(16, "F")), [teen])
        self.assertEqual(list(ranges.for_age_and_sex(34, "M")), [adult])

    def test_grams_and_kilojoules_units(self):
        energy = Nutrient(unit=Nutrient.Unit.KJ)
        self.assertEqual((self.carbs.short_unit, self.carbs.base_unit), ("g", "g"))
        self.assertEqual((energy.short_unit, energy.base_unit), ("kJ", "kJ"))


class MacronutrientSeedTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.protein = Nutrient.objects.get(code="protein")
        cls.fibre = Nutrient.objects.get(code="fibre")
        cls.carbohydrate = Nutrient.objects.get(code="carbohydrate")
        cls.fat = Nutrient.objects.get(code="fat")
        cls.sugars = Nutrient.objects.get(code="sugars")
        cls.energy = Nutrient.objects.get(code="energy")

    def amount(self, user, nutrient):
        return NutrientRequirement.objects.for_user(user, nutrient).amount

    def test_protein_follows_efsa_reference_body_weights(self):
        expected = [
            (15, "M", "52"), (15, "F", "46"),
            (16, "M", "56"), (16, "F", "47"),
            (17, "M", "58"), (17, "F", "48"),
            (34, "M", "62"), (34, "F", "52"),
            (70, "M", "61"), (70, "F", "55"),
        ]
        for age, sex, amount in expected:
            with self.subTest(age=age, sex=sex):
                self.assertEqual(self.amount(make_user(age=age, sex=sex), self.protein), Decimal(amount))

    def test_protein_is_a_pri(self):
        requirement = NutrientRequirement.objects.for_user(make_user(), self.protein)
        self.assertEqual(requirement.value_type, NutrientRequirement.ValueType.PRI)

    def test_protein_rises_in_pregnancy_and_breastfeeding_for_each_age_group(self):
        expected = [
            (34, Condition.PREGNANT, "80"), (65, Condition.PREGNANT, "83"),
            (34, Condition.BREASTFEEDING, "71"), (65, Condition.BREASTFEEDING, "74"),
        ]
        for age, condition, amount in expected:
            with self.subTest(age=age, condition=condition):
                user = make_user(age=age, conditions=[condition])
                self.assertEqual(self.amount(user, self.protein), Decimal(amount))

    def test_pregnant_teenagers_keep_the_teen_protein_value(self):
        user = make_user(age=16, conditions=[Condition.PREGNANT])
        self.assertEqual(self.amount(user, self.protein), Decimal("47"))

    def test_fibre_for_adults_is_a_fixed_adequate_intake(self):
        requirement = NutrientRequirement.objects.for_user(make_user(), self.fibre)
        self.assertEqual(requirement.value_type, NutrientRequirement.ValueType.AI)
        self.assertEqual(requirement.daily_amount(make_user()), Decimal("25"))

    def test_fibre_for_teenagers_follows_energy_need(self):
        teen = make_user(age=16, sex="F")
        requirement = NutrientRequirement.objects.for_user(teen, self.fibre)
        mj = EnergyRequirement.objects.mj_for_user(teen)
        self.assertEqual(requirement.daily_amount(teen), (2 * mj).quantize(Decimal("0.01")))

    def test_fibre_has_no_target_for_very_active_teenagers(self):
        teen = make_user(age=16, activity_level="very_active")
        requirement = NutrientRequirement.objects.for_user(teen, self.fibre)
        self.assertIsNone(requirement.daily_amount(teen))

    def test_carbohydrate_and_fat_ranges_are_the_same_from_15(self):
        for age in (15, 34, 85):
            with self.subTest(age=age):
                carbs = IntakeRange.objects.filter(nutrient=self.carbohydrate).for_age_and_sex(age, "F").get()
                fat = IntakeRange.objects.filter(nutrient=self.fat).for_age_and_sex(age, "M").get()
                self.assertEqual((carbs.min_percent, carbs.max_percent), (45, 60))
                self.assertEqual((fat.min_percent, fat.max_percent), (20, 35))

    def test_sugars_have_no_target_of_any_kind(self):
        self.assertFalse(self.sugars.requirements.exists())
        self.assertFalse(self.sugars.intake_ranges.exists())
        self.assertFalse(self.sugars.upper_limits.exists())

    def test_energy_is_a_hidden_kilojoule_row_without_targets(self):
        self.assertEqual((self.energy.kind, self.energy.unit), (Nutrient.Kind.ENERGY, Nutrient.Unit.KJ))
        self.assertFalse(self.energy.requirements.exists())
        self.assertFalse(self.energy.intake_ranges.exists())


class NutrientFormTests(TestCase):
    def test_only_forms_with_their_own_rules_exist(self):
        by_nutrient = {}
        for form in NutrientForm.objects.select_related("nutrient"):
            by_nutrient.setdefault(form.nutrient.code, set()).add(form.code)
        self.assertEqual(by_nutrient, {
            "folate": {"folic_acid", "methylfolate"},
            "niacin": {"nicotinic_acid", "nicotinamide"},
            "vitamin_a": {"preformed_vitamin_a", "beta_carotene"},
        })

    def test_folic_acid_and_methylfolate_count_1_7_times_toward_dfe(self):
        for code in ("folic_acid", "methylfolate"):
            with self.subTest(code=code):
                self.assertEqual(NutrientForm.objects.get(code=code).factor, Decimal("1.7"))

    def test_only_preformed_vitamin_a_counts_toward_retinol(self):
        retinol = Nutrient.objects.get(code="retinol")
        self.assertEqual(NutrientForm.objects.get(code="preformed_vitamin_a").component, retinol)
        self.assertIsNone(NutrientForm.objects.get(code="beta_carotene").component)

    def test_niacin_form_limits_point_to_their_forms(self):
        for limit in UpperLimit.objects.filter(nutrient__code="niacin", applies_to=UpperLimit.AppliesTo.FORM):
            with self.subTest(limit=limit.form_note):
                self.assertEqual(limit.form.name.lower(), limit.form_note)

    def test_a_form_limit_must_say_which_form(self):
        niacin = Nutrient.objects.get(code="niacin")
        source = Source.objects.create(title="Test source", year=2026, url="https://example.com")
        with self.assertRaises(IntegrityError), transaction.atomic():
            UpperLimit.objects.create(
                nutrient=niacin, age_min=18, amount=Decimal("5"),
                applies_to=UpperLimit.AppliesTo.FORM, source=source,
            )

    def test_factor_must_be_positive(self):
        folate = Nutrient.objects.get(code="folate")
        source = Source.objects.create(title="Test source", year=2026, url="https://example.com")
        with self.assertRaises(IntegrityError), transaction.atomic():
            NutrientForm.objects.create(nutrient=folate, code="test_form", name="Test", factor=0, source=source)


class SolubilityTests(TestCase):

    def test_vitamins_a_d_e_and_k_are_fat_soluble(self):
        fat = set(Nutrient.objects.filter(kind=Nutrient.Kind.VITAMIN).filter(
            code__in=Nutrient.FAT_SOLUBLE).values_list("symbol", flat=True))
        self.assertEqual(fat, {"A", "D", "E", "K", "Ret"})

    def test_every_fat_soluble_code_is_a_real_vitamin(self):
        codes = set(Nutrient.objects.filter(kind=Nutrient.Kind.VITAMIN).values_list("code", flat=True))
        self.assertLessEqual(Nutrient.FAT_SOLUBLE, codes)

    def test_b_vitamins_and_c_are_water_soluble(self):
        for code in ("thiamin", "folate", "vitamin_b12", "vitamin_c"):
            with self.subTest(code=code):
                self.assertFalse(Nutrient.objects.get(code=code).is_fat_soluble)


class SourceTests(TestCase):

    def test_no_paper_is_stored_twice(self):
        pairs = list(Source.objects.values_list("title", "year"))
        self.assertEqual(len(pairs), len(set(pairs)))

    def test_energy_needs_and_increments_cite_the_same_source(self):
        requirement_sources = set(EnergyRequirement.objects.values_list("source", flat=True))
        increment_sources = set(EnergyIncrement.objects.values_list("source", flat=True))
        self.assertEqual(len(requirement_sources), 1)
        self.assertEqual(increment_sources, requirement_sources)

    def test_the_same_paper_under_another_link_is_refused(self):
        source = Source.objects.first()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Source.objects.create(title=source.title, year=source.year, url="https://example.org/same-paper")

