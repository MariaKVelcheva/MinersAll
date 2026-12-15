from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import TYPE_CHECKING, Literal

from django.utils.translation import gettext_lazy as _

from minersAll.foods.ciqual import LOWER_BOUNDS
from minersAll.foods.models import FoodNutrient
from minersAll.journal.models import FoodLog
from minersAll.nutrients.models import (
    EnergyRequirement,
    IntakeRange,
    Nutrient,
    NutrientRequirement,
    UpperLimit,
)
from minersAll.nutrients.querysets import (
    ENERGY_GAP_ACTIVITY,
    ENERGY_GAP_AGE,
    KJ_PER_KCAL,
    EnergyBreakdown,
    ProfileUser,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

HUNDRED = Decimal("100")
MG_PER_GRAM = Decimal("1000")

# EU food labelling rule (Regulation (EU) No 1169/2011, Annex I): salt = sodium × 2.5.
SODIUM = "sodium"
SALT_PER_SODIUM = Decimal("2.5")

# Energy per gram, from the same EU rule (Regulation (EU) No 1169/2011,
# Annex XIV), so the shares match CIQUAL's energy column, which uses it too.
# Only nutrients with a reference intake range need one.
KJ_PER_GRAM: dict[str, Decimal] = {
    "carbohydrate": Decimal("17"),
    "fat": Decimal("37"),
}

TARGET_LABELS: dict[str, str] = {
    NutrientRequirement.ValueType.PRI: _("PRI"),
    NutrientRequirement.ValueType.AI: _("AI"),
    NutrientRequirement.ValueType.SAFE_AND_ADEQUATE: _("safe and adequate"),
}

# Short notes shown under a target, where the number needs context to be read right.
TARGET_NOTES: dict[str, str] = {
    "vitamin_d": _("assumes little sun"),
}

# Why a nutrient has no target for this user. Only per-MJ targets (thiamin,
# niacin) can be missing: every other target has an EFSA row from 15 years up.
NO_TARGET_REASONS: dict[str, str] = {
    ENERGY_GAP_AGE: _("depends on your energy need, which EFSA doesn't give for your age"),
    ENERGY_GAP_ACTIVITY: _("depends on your energy need, which EFSA doesn't give for your activity level at your age"),
}
NO_TARGET_FALLBACK: str = _("no EFSA value for your age group")
# Nutrients with no target for everyone, whatever the profile.
NO_TARGET_NOTES: dict[str, str] = {
    # EFSA (2022): no UL and no safe level; added and free sugars "as low as
    # possible". CIQUAL's column is total sugars, fruit and milk sugars included.
    "sugars": _("EFSA advises as little added and free sugar as possible; this total includes fruit and milk sugars"),
}

# How a share of energy compares with EFSA's reference intake range.
RANGE_LABELS: dict[str, str] = {
    "below": _("below EFSA's range of %(min)s–%(max)s%% of energy"),
    "within": _("within EFSA's range of %(min)s–%(max)s%% of energy"),
    "above": _("above EFSA's range of %(min)s–%(max)s%% of energy"),
}
# The same, short, for the readings table, where the range is in the next column.
RANGE_NOTES: dict[str, str] = {
    "below": _("below the range"),
    "within": _("within the range"),
    "above": _("above the range"),
}
NO_SHARE_LABEL: str = _("needs the energy of the foods eaten, which the food data doesn't give")

# Why a nutrient has no upper limit, from EFSA's overview of upper limits
# (version 11, August 2025): "No adequate data to derive a UL" for all but B12,
# which has "No defined adverse effects".
NO_LIMIT_NOTES: dict[str, str] = {
    "vitamin_b12": _("no adverse effects defined"),
}
NO_LIMIT_FALLBACK: str = _("too little data to set one")
# Macronutrients are not in EFSA's overview of upper limits: each note comes
# from the nutrient's own opinion, and a macronutrient without one shows none.
MACRO_NO_LIMIT_NOTES: dict[str, str] = {
    # EFSA protein opinion (2012): too little data for a UL; up to twice the
    # PRI is eaten by some active, healthy adults and considered safe.
    "protein": _("too little data to set one; twice the PRI is considered safe for adults"),
    # EFSA sugars opinion (2022): neither a UL nor a safe level could be set.
    "sugars": _("no safe level could be set"),
}


class _Unset(Enum):
    TOKEN = 0


@dataclass
class LimitRow:
    """One limit as the readings table shows it."""
    amount: Decimal
    unit: str      # plain mass for limits on one form or on added nutrients
    subject: str   # what the limit is about, if not the whole nutrient
    kind: str      # "UL", "safe level of intake"…
    scope: str     # e.g. "supplements and fortified foods only"


def describe_limit(nutrient: Nutrient, limit: UpperLimit) -> LimitRow:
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
    # For nutrients with a reference intake range (carbohydrates, fat).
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
    # The amount the limit is compared with: the total for limits on all sources,
    # a component's amount for limits measured on it (retinol for vitamin A),
    # None when food can't be checked against the limit (added forms only).
    limited_amount: Decimal | None = None
    target_type: str = ""
    # Every limit that applies, one per form (niacin has two). `limit` is the first.
    limits: list[UpperLimit] = field(default_factory=list)
    # Why the food data can only give a lower bound (niacin), or "".
    lower_bound_note: str = ""
    # Why there is no target, when there is none.
    no_target_reason: str = ""
    # EFSA's reference intake range, in % of the day's energy (carbohydrates, fat).
    intake_range: IntakeRange | None = None
    # Energy eaten that day, in kJ: what the shares are a share of.
    day_energy_kj: Decimal | None = None

    @property
    def is_over_limit(self) -> bool:
        return (
            self.limit is not None
            and self.limited_amount is not None
            and self.limited_amount > self.limit.amount
        )

    @property
    def status(self) -> str:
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
    def energy_share(self) -> Decimal | None:
        """Share of the day's energy that comes from this nutrient, in %
        (not rounded: the range check needs the exact value)."""
        kj_per_gram = KJ_PER_GRAM.get(self.nutrient.code)
        if kj_per_gram is None or not self.day_energy_kj:
            return None
        return self.amount * kj_per_gram / self.day_energy_kj * HUNDRED

    @property
    def range_status(self) -> str | None:
        share = self.energy_share
        if self.intake_range is None or share is None:
            return None
        if share < self.intake_range.min_percent:
            return self.BELOW
        if share > self.intake_range.max_percent:
            return self.ABOVE
        return self.WITHIN

    @property
    def range_status_label(self) -> str:
        """How the share compares with the range, or why there is no share."""
        if self.intake_range is None or not self.logged:
            return ""
        status = self.range_status
        if status is None:
            return NO_SHARE_LABEL
        return RANGE_LABELS[status] % {
            "min": self.intake_range.min_percent, "max": self.intake_range.max_percent,
        }

    @property
    def range_status_note(self) -> str:
        """Short form of range_status_label, for the readings table."""
        status = self.range_status
        if status is None:
            return self.range_status_label
        return RANGE_NOTES[status]

    @property
    def kcal(self) -> Decimal | None:
        """The same energy in kcal, for the energy row only."""
        if self.nutrient.kind != Nutrient.Kind.ENERGY:
            return None
        return self.amount / KJ_PER_KCAL

    @property
    def percent(self) -> int | None:
        if not self.target:
            return None
        return int(self.amount / self.target * HUNDRED)

    @property
    def fill(self) -> int:
        if self.range_status == self.WITHIN:
            return 100
        if self.percent is None:
            return 0
        return min(self.percent, 100)

    @property
    def lower_bound(self) -> bool:
        return bool(self.lower_bound_note)

    @property
    def salt_grams(self) -> Decimal | None:
        if self.nutrient.code != SODIUM:
            return None
        return self.amount * SALT_PER_SODIUM / MG_PER_GRAM

    @property
    def target_label(self) -> str:
        return TARGET_LABELS.get(self.target_type, "")

    @property
    def target_title(self) -> str:
        """Full name of the target type, for a tooltip: "Population reference intake"."""
        if not self.target_type:
            return ""
        return str(NutrientRequirement.ValueType(self.target_type).label)

    @property
    def target_note(self) -> str:
        return TARGET_NOTES.get(self.nutrient.code, "")

    @property
    def no_limit_note(self) -> str:
        if self.limits:
            return ""
        if self.nutrient.kind == Nutrient.Kind.MACRONUTRIENT:
            return MACRO_NO_LIMIT_NOTES.get(self.nutrient.code, "")
        if self.nutrient.kind == Nutrient.Kind.ENERGY:
            return ""
        return NO_LIMIT_NOTES.get(self.nutrient.code, NO_LIMIT_FALLBACK)

    @property
    def limit_rows(self) -> list[LimitRow]:
        return [describe_limit(self.nutrient, limit) for limit in self.limits]

    @property
    def component(self) -> Nutrient | None:
        """The component a limit is measured on (retinol), or None."""
        if self.limit is None:
            return None
        return self.limit.measured_on


def daily_summary(
    user: ProfileUser,
    day: date,
    *,
    logs: Sequence[FoodLog] | None = None,
    energy: EnergyBreakdown | None | Literal[_Unset.TOKEN] = _Unset.TOKEN,
) -> list[NutrientTotal]:
    resolved_logs = (
        list(FoodLog.objects.filter(user=user, eaten_on=day))
        if logs is None
        else list(logs)
    )
    if resolved_logs:
        values = {
            (value.food_id, value.nutrient_id): value
            for value in FoodNutrient.objects.filter(
                food_id__in={log.food_id for log in resolved_logs}
            )
        }
    else:
        values = {}

    requirements = NutrientRequirement.objects.by_nutrient_for_user(user)
    limits = UpperLimit.objects.every_form_by_nutrient_for_user(user)
    ranges = {row.nutrient_id: row for row in IntakeRange.objects.for_age_and_sex(user.age, user.sex)}

    resolved_energy = (
        EnergyRequirement.objects.breakdown_for(user)
        if isinstance(energy, _Unset)
        else energy
    )
    mj_per_day = resolved_energy.total if resolved_energy is not None else None
    # Only asked when the energy value is missing, so a normal day costs no query.
    energy_gap = EnergyRequirement.objects.gap_for(user) if mj_per_day is None else None

    totals: dict[int, NutrientTotal] = {}
    for nutrient in Nutrient.objects.all():
        amount = Decimal("0")
        below_detection = False
        missing_data = False

        for log in resolved_logs:
            value = values.get((log.food_id, nutrient.id))
            if value is None:
                missing_data = True
            elif value.qualifier != FoodNutrient.Qualifier.EXACT:
                below_detection = True
            elif value.amount_per_100g is not None:
                amount += value.amount_per_100g * log.grams / HUNDRED

        requirement = requirements.get(nutrient.id)
        nutrient_limits = limits.get(nutrient.id, [])
        target = requirement.amount_for_energy(mj_per_day) if requirement else None
        totals[nutrient.id] = NutrientTotal(
            nutrient=nutrient,
            amount=amount,
            target=target,
            limit=nutrient_limits[0] if nutrient_limits else None,
            logged=bool(resolved_logs),
            below_detection=below_detection,
            missing_data=missing_data,
            target_type=requirement.value_type if requirement else "",
            limits=nutrient_limits,
            lower_bound_note=LOWER_BOUNDS.get(nutrient.code, ""),
            no_target_reason=no_target_reason(nutrient, requirement, target, energy_gap, ranges.get(nutrient.id)),
            intake_range=ranges.get(nutrient.id),
        )

    energy_kj = next(
        (total.amount for total in totals.values() if total.nutrient.kind == Nutrient.Kind.ENERGY), None,
    )
    for total in totals.values():
        total.limited_amount = limited_amount(total, totals)
        total.day_energy_kj = energy_kj

    # Components (retinol) are only there to check a limit: they get no tile.
    return [total for total in totals.values() if total.nutrient.component_of_id is None]


def no_target_reason(
    nutrient: Nutrient,
    requirement: NutrientRequirement | None,
    target: Decimal | None,
    energy_gap: str | None,
    intake_range: IntakeRange | None,
) -> str:
    # A range is a target too; energy never has one, by design.
    if target is not None or intake_range is not None or nutrient.kind == Nutrient.Kind.ENERGY:
        return ""
    if nutrient.code in NO_TARGET_NOTES:
        return NO_TARGET_NOTES[nutrient.code]
    if requirement is not None and requirement.basis == NutrientRequirement.Basis.PER_MJ:
        return NO_TARGET_REASONS.get(energy_gap or "", NO_TARGET_FALLBACK)
    return NO_TARGET_FALLBACK


def limited_amount(total: NutrientTotal, totals: dict[int, NutrientTotal]) -> Decimal | None:
    limit = total.limit
    if limit is None:
        return None
    if limit.measured_on_id is not None:
        component_total = totals.get(limit.measured_on_id)
        return component_total.amount if component_total is not None else None
    if limit.applies_to == UpperLimit.AppliesTo.ALL:
        return total.amount
    return None

