from dataclasses import dataclass
from decimal import Decimal

from django.db import models
from django.db.models import Case, IntegerField, Max, Q, Value, When


class PopulationQuerySet(models.QuerySet):
    def for_age_and_sex(self, age, sex):
        if age is None or not sex:
            return self.none()
        return self.filter(
            Q(sex=sex) | Q(sex=""),
            Q(age_max__isnull=True) | Q(age_max__gte=age),
            age_min__lte=age,
        )


class ConditionalQuerySet(PopulationQuerySet):
    def ranked_for(self, user, prefer):
        return (
            self.for_age_and_sex(user.age, user.sex)
            .filter(Q(condition__isnull=True) | Q(condition__in=user.conditions.all()))
            .annotate(
                is_general=Case(
                    When(condition__isnull=True, then=Value(1)),
                    default=Value(0),
                    output_field=IntegerField(),
                )
            )
            .order_by("nutrient_id", "is_general", prefer)
        )

    def best_match(self, user, prefer):
        return self.ranked_for(user, prefer).first()

    def best_by_nutrient(self, user, prefer):
        best = {}
        for row in self.ranked_for(user, prefer):
            best.setdefault(row.nutrient_id, row)
        return best


class RequirementQuerySet(ConditionalQuerySet):
    PREFER = "-amount"

    def for_user(self, user, nutrient):
        return self.filter(nutrient=nutrient).best_match(user, self.PREFER)

    def by_nutrient_for_user(self, user):
        return self.best_by_nutrient(user, self.PREFER)


class UpperLimitQuerySet(ConditionalQuerySet):
    PREFER = "amount"

    def for_user(self, user, nutrient):
        return self.filter(nutrient=nutrient).best_match(user, self.PREFER)

    def by_nutrient_for_user(self, user):
        return self.best_by_nutrient(user, self.PREFER)


KJ_PER_KCAL = Decimal("4.184")


@dataclass(frozen=True)
class EnergyBreakdown:
    base: Decimal
    condition: Decimal
    personal: Decimal

    @property
    def total(self):
        return self.base + self.condition + self.personal


class EnergyQuerySet(PopulationQuerySet):
    def breakdown_for(self, user):
        row = (
            self.for_age_and_sex(user.age, user.sex)
            .filter(pal=user.physical_activity_level)
            .first()
        )

        if row is None:
            return None
        return EnergyBreakdown(
            base=row.mj_per_day,
            condition=self.increment_for(user),
            personal=(user.extra_energy_kcal * KJ_PER_KCAL / 1000).quantize(Decimal("0.01")),
        )

    def mj_for_user(self, user):
        breakdown = self.breakdown_for(user)
        return breakdown.total if breakdown else None

    def increment_for(self, user):
        from minersAll.nutrients.models import EnergyIncrement

        increment = EnergyIncrement.objects.filter(
            condition__in=user.conditions.all(),
        ).aggregate(highest=Max("mj_per_day"))["highest"]
        return increment or Decimal("0")

