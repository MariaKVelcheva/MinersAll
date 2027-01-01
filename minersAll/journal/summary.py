from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal

from django.utils.translation import gettext_lazy as _

from minersAll.common.science_notes import READING_NOTES
from minersAll.foods.ciqual import LOWER_BOUNDS, DATA_NOTES
from minersAll.foods.models import FoodNutrient
from minersAll.journal.models import FoodLog
from minersAll.nutrients.models import EnergyRequirement, IntakeRange, Nutrient, NutrientRequirement, UpperLimit
from minersAll.nutrients.querysets import ENERGY_GAP_ACTIVITY, ENERGY_GAP_AGE, KJ_PER_KCAL
from minersAll.supplements.models import ProductIngredient, SupplementLog

HUNDRED = Decimal("100")
ZERO = Decimal("0")

# EU food labelling rule (Regulation (EU) No 1169/2011, Annex I): salt = sodium × 2.5.
SODIUM = "sodium"
SALT_PER_SODIUM = Decimal("2.5")

# Energy per gram, from the same EU rule (Regulation (EU) No 1169/2011,
# Annex XIV), so the shares match CIQUAL's energy column, which uses it too.
# Only nutrients with a reference intake range need one.
KJ_PER_GRAM = {
    "carbohydrate": Decimal("17"),
    "fat": Decimal("37"),
}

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
# Nutrients with no target for everyone, whatever the profile.
NO_TARGET_NOTES = {
    # EFSA (2022): no UL and no safe level; added and free sugars "as low as
    # possible". CIQUAL's column is total sugars, fruit and milk sugars included.
    "sugars": _("EFSA advises as little added and free sugar as possible; this total includes fruit and milk sugars"),
}

# How a share of energy compares with EFSA's reference intake range.
RANGE_LABELS = {
    "below": _("below EFSA's range of %(min)s–%(max)s%% of energy"),
    "within": _("within EFSA's range of %(min)s–%(max)s%% of energy"),
    "above": _("above EFSA's range of %(min)s–%(max)s%% of energy"),
}
# The same, short, for the readings table, where the range is in the next column.
RANGE_NOTES = {
    "below": _("below the range"),
    "within": _("within the range"),
    "above": _("above the range"),
}
NO_SHARE_LABEL = _("needs the energy of the foods eaten, which the food data doesn't give")

# Why a nutrient has no upper limit, from EFSA's overview of upper limits
# (version 11, August 2025): "No adequate data to derive a UL" for all but B12,
# which has "No defined adverse effects".
NO_LIMIT_NOTES = {
    "vitamin_b12": _("no adverse effects defined"),
}
NO_LIMIT_FALLBACK = _("too little data to set one")
# Macronutrients are not in EFSA's overview of upper limits: each note comes
# from the nutrient's own opinion, and a macronutrient without one shows none.
MACRO_NO_LIMIT_NOTES = {
    # EFSA protein opinion (2012): too little data for a UL; up to twice the
    # PRI is eaten by some active, healthy adults and considered safe.
    "protein": _("too little data to set one; twice the PRI is considered safe for adults"),
    # EFSA sugars opinion (2022): neither a UL nor a safe level could be set.
    "sugars": _("no safe level could be set"),
}


@dataclass
class LimitRow:
    """One limit as the readings table shows it."""
    amount: Decimal
    unit: str      # plain mass for limits on one form or on added nutrients
    subject: str   # what the limit is about, if not the whole nutrient
    kind: str      # "UL", "safe level of intake"…
    scope: str     # e.g. "supplements and fortified foods only"
    over: bool = False
    note: str = ""
    # What the limit is compared with, shown when it differs from the total:
    # supplements only (folate, magnesium) or one form (niacin).
    checked: Decimal | None = None


# Limits on supplements and fortified foods: the app knows the supplements,
# but CIQUAL doesn't say which foods are fortified.
ADDED_LIMIT_NOTE = _("compared with your supplements; fortified foods can't be told apart in the food data")


def describe_limit(nutrient, limit, over=False, checked=None):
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
    note = ADDED_LIMIT_NOTE if limit.applies_to == UpperLimit.AppliesTo.ADDED else ""
    shows_checked = limit.measured_on_id is None and limit.applies_to != UpperLimit.AppliesTo.ALL
    return LimitRow(
        amount=limit.amount, unit=unit, subject=subject, kind=kind, scope=scope, over=over, note=note,
        checked=checked if shows_checked and checked else None,
    )


@dataclass
class SupplementIntake:
    """What the day's supplements add, in the units each check needs."""
    logged: bool = False
    # Nutrient id → amount in the nutrient's own unit (µg DFE for folate).
    by_nutrient: dict = field(default_factory=lambda: defaultdict(Decimal))
    # Nutrient id → amount as printed on the labels (µg folic acid, not DFE):
    # what "supplements and fortified foods only" limits are about.
    as_labelled: dict = field(default_factory=lambda: defaultdict(Decimal))
    # Form id → amount as printed (nicotinic acid, nicotinamide).
    by_form: dict = field(default_factory=lambda: defaultdict(Decimal))
    # Component id → amount as printed (retinol from preformed vitamin A).
    by_component: dict = field(default_factory=lambda: defaultdict(Decimal))


def supplement_intake(user, day):
    logs = list(SupplementLog.objects.filter(user=user, taken_on=day))
    intake = SupplementIntake(logged=bool(logs))
    if not logs:
        # A day without supplements costs one query, not two.
        return intake

    ingredients = defaultdict(list)
    for ingredient in ProductIngredient.objects.filter(
        product_id__in={log.product_id for log in logs},
    ).select_related("form"):
        ingredients[ingredient.product_id].append(ingredient)

    for log in logs:
        for ingredient in ingredients[log.product_id]:
            label_amount = ingredient.amount_per_unit * log.units
            intake.by_nutrient[ingredient.nutrient_id] += ingredient.amount_in_nutrient_unit * log.units
            intake.as_labelled[ingredient.nutrient_id] += label_amount
            if ingredient.form_id is not None:
                intake.by_form[ingredient.form_id] += label_amount
                if ingredient.form.component_id is not None:
                    intake.by_component[ingredient.form.component_id] += label_amount
    return intake


@dataclass
class FoodPart:
    amount: Decimal = ZERO
    # Empty when CIQUAL has no value for this food and nutrient.
    qualifier: str = ""


@dataclass
class NutrientTotal:
    EMPTY = "empty"
    OVER = "over"
    NO_TARGET = "no_target"
    IN_RANGE = "in_range"
    BELOW = "below"
    WITHIN = "within"
    ABOVE = "above"

    nutrient: Nutrient
    amount: Decimal
    target: Decimal | None
    limit: UpperLimit | None
    logged: bool
    below_detection: bool
    missing_data: bool
    # Part of `amount` that comes from supplements, in the nutrient's unit.
    supplement_amount: Decimal = ZERO
    # The amount each limit is compared with, in the same order as `limits`:
    # the total for limits on all sources, the supplements as labelled for
    # "supplements only" limits, one form's amount for limits on a form, a
    # component's total for limits measured on it. None: can't be checked.
    limit_amounts: list = field(default_factory=list)
    target_type: str = ""
    limits: list = field(default_factory=list)
    lower_bound_note: str = ""
    data_note: str = ""
    no_target_reason: str = ""
    intake_range: IntakeRange | None = None
    day_energy_kj: Decimal | None = None
    # FoodLog id → FoodPart: the pieces `amount` is added up from.
    by_log: dict = field(default_factory=dict)

    @property
    def over_limits(self):
        """One flag per limit, in the same order as `limits`."""
        return [
            checked is not None and checked > limit.amount
            for limit, checked in zip(self.limits, self.limit_amounts)
        ]

    @property
    def is_over_limit(self):
        return any(self.over_limits)

    @property
    def limited_amount(self):
        """The amount the first limit is compared with (retinol for vitamin A)."""
        return self.limit_amounts[0] if self.limit_amounts else None

    @property
    def status(self):
        if not self.logged:
            return self.EMPTY
        if self.is_over_limit:
            return self.OVER
        if self.intake_range is not None:
            return self.range_status or self.NO_TARGET
        if self.target is None:
            return self.NO_TARGET
        return self.IN_RANGE

    @property
    def energy_share(self):
        kj_per_gram = KJ_PER_GRAM.get(self.nutrient.code)
        if kj_per_gram is None or not self.day_energy_kj:
            return None
        return self.amount * kj_per_gram / self.day_energy_kj * HUNDRED

    @property
    def range_status(self):
        share = self.energy_share
        if self.intake_range is None or share is None:
            return None
        if share < self.intake_range.min_percent:
            return self.BELOW
        if share > self.intake_range.max_percent:
            return self.ABOVE
        return self.WITHIN

    @property
    def range_status_label(self):
        if self.intake_range is None or not self.logged:
            return ""
        status = self.range_status
        if status is None:
            return NO_SHARE_LABEL
        return RANGE_LABELS[status] % {
            "min": self.intake_range.min_percent, "max": self.intake_range.max_percent,
        }

    @property
    def range_status_note(self):
        """Short form of range_status_label, for the readings table."""
        status = self.range_status
        if status is None:
            return self.range_status_label
        return RANGE_NOTES[status]

    @property
    def kcal(self):
        """The same energy in kcal, for the energy row only."""
        if self.nutrient.kind != Nutrient.Kind.ENERGY:
            return None
        return self.amount / KJ_PER_KCAL

    @property
    def percent(self):
        if not self.target:
            return None
        return int(self.amount / self.target * HUNDRED)

    @property
    def fill(self):
        if self.range_status == self.WITHIN:
            return 100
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
    def gems(self):
        """Science notes for this row, by cell: {"eaten": note, "limit": note}."""
        return READING_NOTES.get(self.nutrient.code, {})

    @property
    def no_limit_note(self):
        if self.limits:
            return ""
        if self.nutrient.kind == Nutrient.Kind.MACRONUTRIENT:
            return MACRO_NO_LIMIT_NOTES.get(self.nutrient.code, "")
        if self.nutrient.kind == Nutrient.Kind.ENERGY:
            return ""
        return NO_LIMIT_NOTES.get(self.nutrient.code, NO_LIMIT_FALLBACK)

    @property
    def limit_rows(self):
        return [
            describe_limit(self.nutrient, limit, over, checked)
            for limit, over, checked in zip(self.limits, self.over_limits, self.limit_amounts)
        ]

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

    # Reference values for the age the user was on that day, not today's age.
    requirements = NutrientRequirement.objects.by_nutrient_for_user(user, on=day)
    limits = UpperLimit.objects.every_form_by_nutrient_for_user(user, on=day)
    ranges = {row.nutrient_id: row for row in IntakeRange.objects.for_age_and_sex(user.age_on(day), user.sex)}
    supplements = supplement_intake(user, day)
    mj_per_day = EnergyRequirement.objects.mj_for_user(user, on=day)
    # Only asked when the energy value is missing, so a normal day costs no query.
    energy_gap = EnergyRequirement.objects.gap_for(user, on=day) if mj_per_day is None else None

    totals = {}
    for nutrient in Nutrient.objects.all():
        amount = Decimal("0")
        below_detection = False
        missing_data = False
        by_log = {}

        for log in logs:
            value = values.get((log.food_id, nutrient.id))
            if value is None:
                missing_data = True
                by_log[log.pk] = FoodPart()
            elif value.qualifier != FoodNutrient.Qualifier.EXACT:
                below_detection = True
                by_log[log.pk] = FoodPart(qualifier=value.qualifier)
            else:
                part = value.amount_per_100g * log.grams / HUNDRED
                amount += part
                by_log[log.pk] = FoodPart(amount=part, qualifier=value.qualifier)

        supplement_amount = supplements.by_nutrient[nutrient.id] + supplements.by_component[nutrient.id]
        amount += supplement_amount

        requirement = requirements.get(nutrient.id)
        nutrient_limits = limits.get(nutrient.id, [])
        target = requirement.amount_for_energy(mj_per_day) if requirement else None
        totals[nutrient.id] = NutrientTotal(
            nutrient=nutrient,
            amount=amount,
            target=target,
            limit=nutrient_limits[0] if nutrient_limits else None,
            logged=bool(logs) or supplements.logged,
            below_detection=below_detection,
            missing_data=missing_data,
            supplement_amount=supplement_amount,
            target_type=requirement.value_type if requirement else "",
            limits=nutrient_limits,
            lower_bound_note=LOWER_BOUNDS.get(nutrient.code, ""),
            data_note=DATA_NOTES.get(nutrient.code, ""),
            no_target_reason=no_target_reason(nutrient, requirement, target, energy_gap, ranges.get(nutrient.id)),
            intake_range=ranges.get(nutrient.id),
            by_log=by_log,
        )

    energy_kj = next(
        (total.amount for total in totals.values() if total.nutrient.kind == Nutrient.Kind.ENERGY), None,
    )
    for total in totals.values():
        total.limit_amounts = [limit_amount(limit, total, totals, supplements) for limit in total.limits]
        total.day_energy_kj = energy_kj

    # Components (retinol) are only there to check a limit: they get no tile.
    return [total for total in totals.values() if total.nutrient.component_of_id is None]


def no_target_reason(nutrient, requirement, target, energy_gap, intake_range):
    # A range is a target too; energy never has one, by design.
    if target is not None or intake_range is not None or nutrient.kind == Nutrient.Kind.ENERGY:
        return ""
    if nutrient.code in NO_TARGET_NOTES:
        return NO_TARGET_NOTES[nutrient.code]
    if requirement is not None and requirement.basis == NutrientRequirement.Basis.PER_MJ:
        return NO_TARGET_REASONS.get(energy_gap, NO_TARGET_FALLBACK)
    return NO_TARGET_FALLBACK


def limit_amount(limit, total, totals, supplements):
    """The amount one limit is compared with, or None if it can't be checked."""
    if limit.measured_on_id is not None:
        # Retinol: from food and from preformed vitamin A supplements.
        return totals[limit.measured_on_id].amount
    if limit.applies_to == UpperLimit.AppliesTo.ALL:
        return total.amount
    if limit.applies_to == UpperLimit.AppliesTo.ADDED:
        # As labelled: the folic acid limit is in µg of folic acid, not DFE.
        return supplements.as_labelled.get(limit.nutrient_id, ZERO)
    if limit.form_id is not None:
        return supplements.by_form.get(limit.form_id, ZERO)
    return None

