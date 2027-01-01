"""What each logged food brings to the day, read from the day's totals.

No queries here: daily_summary already multiplied every food by its weight to
add up the day, and NutrientTotal.by_log keeps those pieces.
"""
from dataclasses import dataclass, field

from django.utils.translation import gettext_lazy as _

from minersAll.foods.models import FoodNutrient
from minersAll.journal.models import FoodLog
from minersAll.journal.summary import HUNDRED, FoodPart, NutrientTotal
from minersAll.nutrients.models import Nutrient

# How many nutrients show next to a food before it is opened.
HIGHLIGHTS = 3

GROUP_LABELS = {
    Nutrient.Kind.MINERAL: _("Minerals"),
    Nutrient.Kind.VITAMIN: _("Vitamins"),
    Nutrient.Kind.MACRONUTRIENT: _("Macronutrients"),
}

# Shown instead of an amount when there is no measured value.
NO_AMOUNT_LABELS = {
    "": _("no data"),
    FoodNutrient.Qualifier.LESS_THAN: _("too little to measure"),
    FoodNutrient.Qualifier.TRACES: _("traces"),
}


@dataclass
class FoodLine:
    """One nutrient of one logged food."""
    total: NutrientTotal
    part: FoodPart

    @property
    def nutrient(self):
        return self.total.nutrient

    @property
    def no_amount_label(self):
        return NO_AMOUNT_LABELS.get(self.part.qualifier, "")

    @property
    def share(self):
        """This food's part of the day's target, in %, or None without a target."""
        if self.no_amount_label or not self.total.target:
            return None
        return self.part.amount / self.total.target * HUNDRED

    @property
    def percent(self):
        return None if self.share is None else int(self.share)


@dataclass
class LoggedFood:
    log: FoodLog
    # (label, lines) for minerals, vitamins and macronutrients.
    groups: list = field(default_factory=list)
    highlights: list = field(default_factory=list)
    energy: FoodLine | None = None


def logged_foods(logs, totals):
    """One LoggedFood per log, in the same order."""
    return [describe_food(log, totals) for log in logs]


def describe_food(log, totals):
    lines = [FoodLine(total=total, part=total.by_log.get(log.pk, FoodPart())) for total in totals]
    by_kind = {kind: [line for line in lines if line.nutrient.kind == kind] for kind in Nutrient.Kind}
    elements = by_kind[Nutrient.Kind.MINERAL] + by_kind[Nutrient.Kind.VITAMIN]
    ranked = sorted((line for line in elements if line.percent), key=lambda line: line.share, reverse=True)
    return LoggedFood(
        log=log,
        groups=[(label, by_kind[kind]) for kind, label in GROUP_LABELS.items()],
        highlights=ranked[:HIGHLIGHTS],
        energy=next((line for line in by_kind[Nutrient.Kind.ENERGY]), None),
    )



