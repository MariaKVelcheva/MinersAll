from datetime import date
from decimal import Decimal
from itertools import count

from django.test import TestCase

from minersAll.accounts.models import Condition, HealthUser
from minersAll.nutrients.models import (
    EnergyRequirement,
    Nutrient,
    NutrientRequirement,
    Source,
    UpperLimit,
)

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


class SeedDataTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.iron = Nutrient.objects.get(code="iron")
        cls.calcium = Nutrient.objects.get(code="calcium")
        cls.thiamin = Nutrient.objects.get(code="thiamin")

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

