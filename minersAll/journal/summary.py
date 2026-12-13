from dataclasses import dataclass, field
from decimal import Decimal

from django.utils.translation import gettext_lazy as _

from minersAll.foods.ciqual import LOWER_BOUNDS
from minersAll.foods.models import FoodNutrient
from minersAll.journal.models import FoodLog
from minersAll.nutrients.models import EnergyRequirement, Nutrient, NutrientRequirement, UpperLimit
from minersAll.nutrients.querysets import ENERGY_GAP_ACTIVITY, ENERGY_GAP_AGE

HUNDRED = Decimal("100")

# EU food labelling rule (Regulation (EU) No 1169/2011, Annex I): salt = sodium × 2.5.
SODIUM = "sodium"
SALT_PER_SODIUM = Decimal("2.5")

TARGET_LABELS = {
    NutrientRequirement.ValueType.PRI: _("PRI"),
    NutrientRequirement.ValueType.AI: _("AI"),
    NutrientRequirement.ValueType.SAFE_AND_ADEQUATE: _("safe and adequate"),
}

# Short notes shown under a target, where the number needs context to be read right.
TARGET_NOTES = {
    "vitamin_d": _("assumes little sun"),
}

# Why a nutrient has no target for this user. Only per-MJ targets (thiamin,
# niacin) can be missing: every other target has an EFSA row from 15 years up.
NO_TARGET_REASONS = {
    ENERGY_GAP_AGE: _("depends on your energy need, which EFSA doesn't give for your age"),
    ENERGY_GAP_ACTIVITY: _("depends on your energy need, which EFSA doesn't give for your activity level at your age"),
}
NO_TARGET_FALLBACK = _("no EFSA value for your age group")

# Why a nutrient has no upper limit, from EFSA's overview of upper limits
# (version 11, August 2025): "No adequate data to derive a UL" for all but B12,
# which has "No defined adverse effects".
NO_LIMIT_NOTES = {
    "vitamin_b12": _("no adverse effects defined"),
}
NO_LIMIT_FALLBACK = _("too little data to set one")


@dataclass
class LimitRow:
    """One limit as the readings table shows it."""
    amount: Decimal
    unit: str      # plain mass for limits on one form or on added nutrients
    subject: str   # what the limit is about, if not the whole nutrient
    kind: str      # "UL", "safe level of intake"…
    scope: str     # e.g. "supplements and fortified foods only"


def describe_limit(nutrient, limit):
    if limit.measured_on is not None:
        unit, subject = limit.measured_on.short_unit, limit.measured_on.name.lower()
    elif limit.applies_to == UpperLimit.AppliesTo.FORM:
        unit, subject = nutrient.base_unit, limit.form_note
    elif limit.applies_to == UpperLimit.AppliesTo.ADDED:
        unit, subject = nutrient.base_unit, ""
    else:
        unit, subject = nutrient.short_unit, ""
    kind = _("UL") if limit.limit_type == UpperLimit.LimitType.UL else limit.get_limit_type_display().lower()
    scope = limit.get_applies_to_display().lower() if limit.applies_to == UpperLimit.AppliesTo.ADDED else ""
    return LimitRow(amount=limit.amount, unit=unit, subject=subject, kind=kind, scope=scope)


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
    target_type: str = ""
    # Every limit that applies, one per form (niacin has two). `limit` is the first.
    limits: list = field(default_factory=list)
    # Why the food data can only give a lower bound (niacin), or "".
    lower_bound_note: str = ""
    # Why there is no target, when there is none.
    no_target_reason: str = ""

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

    @property
    def lower_bound(self):
        return bool(self.lower_bound_note)

    @property
    def salt_grams(self):
        if self.nutrient.code != SODIUM:
            return None
        return self.amount * SALT_PER_SODIUM / 1000

    @property
    def target_label(self):
        return TARGET_LABELS.get(self.target_type, "")

    @property
    def target_title(self):
        """Full name of the target type, for a tooltip: "Population reference intake"."""
        if not self.target_type:
            return ""
        return NutrientRequirement.ValueType(self.target_type).label

    @property
    def target_note(self):
        return TARGET_NOTES.get(self.nutrient.code, "")

    @property
    def no_limit_note(self):
        if self.limits:
            return ""
        return NO_LIMIT_NOTES.get(self.nutrient.code, NO_LIMIT_FALLBACK)

    @property
    def limit_rows(self):
        return [describe_limit(self.nutrient, limit) for limit in self.limits]

    @property
    def component(self):
        """The component a limit is measured on (retinol), or None."""
        if self.limit is None:
            return None
        return self.limit.measured_on


def daily_summary(user, day):
    logs = list(FoodLog.objects.filter(user=user, eaten_on=day))
    values = {
        (value.food_id, value.nutrient_id): value
        for value in FoodNutrient.objects.filter(food_id__in={log.food_id for log in logs})
    }
    requirements = NutrientRequirement.objects.by_nutrient_for_user(user)
    limits = UpperLimit.objects.every_form_by_nutrient_for_user(user)
    mj_per_day = EnergyRequirement.objects.mj_for_user(user)
    # Only asked when the energy value is missing, so a normal day costs no query.
    energy_gap = EnergyRequirement.objects.gap_for(user) if mj_per_day is None else None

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
        nutrient_limits = limits.get(nutrient.id, [])
        target = requirement.amount_for_energy(mj_per_day) if requirement else None
        totals[nutrient.id] = NutrientTotal(
            nutrient=nutrient,
            amount=amount,
            target=target,
            limit=nutrient_limits[0] if nutrient_limits else None,
            logged=bool(logs),
            below_detection=below_detection,
            missing_data=missing_data,
            target_type=requirement.value_type if requirement else "",
            limits=nutrient_limits,
            lower_bound_note=LOWER_BOUNDS.get(nutrient.code, ""),
            no_target_reason=no_target_reason(requirement, target, energy_gap),
        )

    for total in totals.values():
        total.limited_amount = limited_amount(total, totals)

    # Components (retinol) are only there to check a limit: they get no tile.
    return [total for total in totals.values() if total.nutrient.component_of_id is None]


def no_target_reason(requirement, target, energy_gap):
    if target is not None:
        return ""
    if requirement is not None and requirement.basis == NutrientRequirement.Basis.PER_MJ:
        return NO_TARGET_REASONS.get(energy_gap, NO_TARGET_FALLBACK)
    return NO_TARGET_FALLBACK


def limited_amount(total, totals):
    limit = total.limit
    if limit is None:
        return None
    if limit.measured_on_id is not None:
        return totals[limit.measured_on_id].amount
    if limit.applies_to == UpperLimit.AppliesTo.ALL:
        return total.amount
    return None

