from dataclasses import dataclass
from decimal import Decimal

from minersAll.foods.models import FoodNutrient
from minersAll.journal.models import FoodLog
from minersAll.nutrients.models import Nutrient, NutrientRequirement, UpperLimit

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

    @property
    def is_over_limit(self):
        return (
            self.limit is not None
            and self.limit.applies_to == UpperLimit.AppliesTo.ALL
            and self.amount > self.limit.amount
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

    totals = []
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

        requirement = NutrientRequirement.objects.for_user(user, nutrient)
        totals.append(NutrientTotal(
            nutrient=nutrient,
            amount=amount,
            target=requirement.daily_amount(user) if requirement else None,
            limit=UpperLimit.objects.for_user(user, nutrient),
            logged=bool(logs),
            below_detection=below_detection,
            missing_data=missing_data,
        ))
    return totals

