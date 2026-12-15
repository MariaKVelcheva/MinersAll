from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, ClassVar, Protocol

from django.db import models
from django.db.models import Case, IntegerField, Q, Value, When

if TYPE_CHECKING:
    from django.db.models import QuerySet

    from minersAll.accounts.models import Condition
    from minersAll.nutrients.models import EnergyIncrement, Nutrient, NutrientRequirement, UpperLimit


class ProfileUser(Protocol):
    """Minimal user profile contract needed for nutrient lookups."""

    @property
    def age(self) -> int | None: ...

    sex: str

    @property
    def physical_activity_level(self) -> Decimal | None: ...

    extra_energy_kcal: int

    @property
    def conditions(self) -> models.Manager[Condition]: ...


class PopulationQuerySet(models.QuerySet):
    def for_age_and_sex(self, age: int | None, sex: str) -> QuerySet:
        if age is None or not sex:
            return self.none()
        return self.filter(
            Q(sex=sex) | Q(sex=""),
            Q(age_max__isnull=True) | Q(age_max__gte=age),
            age_min__lte=age,
        )


class ConditionalQuerySet(PopulationQuerySet):
    PREFER: ClassVar[str] = "amount"

    def ranked_for(self, user: ProfileUser, prefer: str) -> QuerySet:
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

    def best_match(self, user: ProfileUser, prefer: str) -> models.Model | None:
        return self.ranked_for(user, prefer).first()

    def best_by_nutrient(self, user: ProfileUser, prefer: str) -> dict[int, models.Model]:
        best: dict[int, models.Model] = {}
        for row in self.ranked_for(user, prefer):
            best.setdefault(row.nutrient_id, row)
        return best


class RequirementQuerySet(ConditionalQuerySet):
    PREFER: ClassVar[str] = "-amount"

    def for_user(self, user: ProfileUser, nutrient: Nutrient) -> NutrientRequirement | None:
        from minersAll.nutrients.models import NutrientRequirement

        row = self.filter(nutrient=nutrient).best_match(user, self.PREFER)
        return row if isinstance(row, NutrientRequirement) else None

    def by_nutrient_for_user(self, user: ProfileUser) -> dict[int, NutrientRequirement]:
        from minersAll.nutrients.models import NutrientRequirement

        return {
            nutrient_id: row
            for nutrient_id, row in self.best_by_nutrient(user, self.PREFER).items()
            if isinstance(row, NutrientRequirement)
        }


class UpperLimitQuerySet(ConditionalQuerySet):
    PREFER: ClassVar[str] = "amount"

    def for_user(self, user: ProfileUser, nutrient: Nutrient) -> UpperLimit | None:
        from minersAll.nutrients.models import UpperLimit

        row = self.filter(nutrient=nutrient).best_match(user, self.PREFER)
        return row if isinstance(row, UpperLimit) else None

    def by_nutrient_for_user(self, user: ProfileUser) -> dict[int, UpperLimit]:
        from minersAll.nutrients.models import UpperLimit

        return {
            nutrient_id: row
            for nutrient_id, row in self.best_by_nutrient(user, self.PREFER).items()
            if isinstance(row, UpperLimit)
        }

    def every_form_by_nutrient_for_user(self, user: ProfileUser) -> dict[int, list[UpperLimit]]:
        """Like by_nutrient_for_user, but a list per nutrient with the best row
        for each form: niacin has one limit per chemical form. The first row of
        each list is the one by_nutrient_for_user would give."""
        from minersAll.nutrients.models import UpperLimit

        best: dict[tuple[int, str], UpperLimit] = {}
        for row in self.ranked_for(user, self.PREFER).select_related("measured_on"):
            if isinstance(row, UpperLimit):
                best.setdefault((row.nutrient_id, row.form_note), row)
        limits: dict[int, list[UpperLimit]] = {}
        for (nutrient_id, _), row in best.items():
            limits.setdefault(nutrient_id, []).append(row)
        return limits


KJ_PER_KCAL = Decimal("4.184")
KJ_PER_MJ = Decimal("1000")
MJ_PRECISION = Decimal("0.01")
ENERGY_GAP_AGE = "age"
ENERGY_GAP_ACTIVITY = "activity"


@dataclass(frozen=True)
class EnergyBreakdown:
    base: Decimal
    condition: Decimal
    personal: Decimal
    condition_name: str = ""

    @property
    def total(self) -> Decimal:
        return self.base + self.condition + self.personal


class EnergyQuerySet(PopulationQuerySet):
    def breakdown_for(self, user: ProfileUser) -> EnergyBreakdown | None:
        pal = user.physical_activity_level
        if pal is None:
            return None
        row = self.for_age_and_sex(user.age, user.sex).filter(pal=pal).first()
        if row is None:
            return None
        increment = self.strongest_increment(user)
        return EnergyBreakdown(
            base=row.mj_per_day,
            condition=increment.mj_per_day if increment else Decimal("0"),
            personal=(user.extra_energy_kcal * KJ_PER_KCAL / KJ_PER_MJ).quantize(MJ_PRECISION),
            condition_name=increment.condition.name if increment else "",
        )

    def gap_for(self, user: ProfileUser) -> str | None:
        rows = self.for_age_and_sex(user.age, user.sex)
        if not rows.exists():
            return ENERGY_GAP_AGE
        pal = user.physical_activity_level
        if pal is None or not rows.filter(pal=pal).exists():
            return ENERGY_GAP_ACTIVITY
        return None

    def mj_for_user(self, user: ProfileUser) -> Decimal | None:
        breakdown = self.breakdown_for(user)
        return breakdown.total if breakdown else None

    def increment_for(self, user: ProfileUser) -> Decimal:
        increment = self.strongest_increment(user)
        return increment.mj_per_day if increment else Decimal("0")

    def strongest_increment(self, user: ProfileUser) -> EnergyIncrement | None:
        from minersAll.nutrients.models import EnergyIncrement

        return (
            EnergyIncrement.objects.filter(condition__in=user.conditions.all())
            .select_related("condition")
            .order_by("-mj_per_day")
            .first()
        )

