from dataclasses import dataclass
from decimal import Decimal

from minersAll.foods.models import FoodNutrient
from minersAll.journal.models import FoodLog
from minersAll.nutrients.models import EnergyRequirement, Nutrient, NutrientRequirement, UpperLimit

HUNDRED = Decimal("100")


@dataclass
class NutrientTotal:
    EMPTY = "empty"
    OVER = "over"
    NO_TARGET = "no_target"
    IN_RANGE = "in_range"

    nutrient: Nutrient
    amount: Decimal
    target: Decimal | None
    limit: UpperLimit | None
    logged: bool
    below_detection: bool
    missing_data: bool
    # The amount the limit is compared with: the total for limits on all sources,
    # a component's amount for limits measured on it (retinol for vitamin A),
    # None when food can't be checked against the limit (added forms only).
    limited_amount: Decimal | None = None

    @property
    def is_over_limit(self):
        return (
            self.limit is not None
            and self.limited_amount is not None
            and self.limited_amount > self.limit.amount
        )

    @property
    def status(self):
        if not self.logged:
            return self.EMPTY
        if self.is_over_limit:
            return self.OVER
        if self.target is None:
            return self.NO_TARGET
        return self.IN_RANGE

    @property
    def percent(self):
        if not self.target:
            return None
        return int(self.amount / self.target * HUNDRED)

    @property
    def fill(self):
        if self.percent is None:
            return 0
        return min(self.percent, 100)


def daily_summary(user, day):
    logs = list(FoodLog.objects.filter(user=user, eaten_on=day))
    values = {
        (value.food_id, value.nutrient_id): value
        for value in FoodNutrient.objects.filter(food_id__in={log.food_id for log in logs})
    }
    requirements = NutrientRequirement.objects.by_nutrient_for_user(user)
    limits = UpperLimit.objects.by_nutrient_for_user(user)
    mj_per_day = EnergyRequirement.objects.mj_for_user(user)

    totals = {}
    for nutrient in Nutrient.objects.all():
        amount = Decimal("0")
        below_detection = False
        missing_data = False

        for log in logs:
            value = values.get((log.food_id, nutrient.id))
            if value is None:
                missing_data = True
            elif value.qualifier != FoodNutrient.Qualifier.EXACT:
                below_detection = True
            else:
                amount += value.amount_per_100g * log.grams / HUNDRED

        requirement = requirements.get(nutrient.id)
        totals[nutrient.id] = NutrientTotal(
            nutrient=nutrient,
            amount=amount,
            target=requirement.amount_for_energy(mj_per_day) if requirement else None,
            limit=limits.get(nutrient.id),
            logged=bool(logs),
            below_detection=below_detection,
            missing_data=missing_data,
        )

    for total in totals.values():
        total.limited_amount = limited_amount(total, totals)

    # Components (retinol) are only there to check a limit: they get no tile.
    return [total for total in totals.values() if total.nutrient.component_of_id is None]


def limited_amount(total, totals):
    limit = total.limit
    if limit is None:
        return None
    if limit.measured_on_id is not None:
        return totals[limit.measured_on_id].amount
    if limit.applies_to == UpperLimit.AppliesTo.ALL:
        return total.amount
    return None

