from __future__ import annotations

from decimal import Decimal, InvalidOperation

from django.utils.translation import gettext_lazy as _

from minersAll.foods.models import FoodNutrient

MISSING = frozenset({"", "-"})
LOWER_BOUNDS: dict[str, str] = {
    "niacin": _("tryptophan not counted"),
}
DATA_NOTES: dict[str, str] = {
    "vitamin_e": _("for some foods, CIQUAL's value may include other forms of vitamin E"),
}
TRACES = "traces"


class CiqualValueError(ValueError):
    pass


def clean_text(value: object) -> str:
    if value is None:
        return ""
    return " ".join(str(value).split())


def parse_value(raw: object) -> tuple[Decimal | None, FoodNutrient.Qualifier] | None:
    text = clean_text(raw)
    if text in MISSING:
        return None
    if text.casefold() == TRACES:
        return None, FoodNutrient.Qualifier.TRACES

    qualifier = FoodNutrient.Qualifier.EXACT
    if text.startswith("<"):
        qualifier = FoodNutrient.Qualifier.LESS_THAN
        text = text[1:].strip()

    try:
        amount = Decimal(text.replace(",", "."))
    except InvalidOperation:
        raise CiqualValueError(f"Unexpected CIQUAL value: {raw!r}") from None

    if not amount.is_finite() or amount < 0:
        raise CiqualValueError(f"Unexpected CIQUAL value: {raw!r}")

    return amount, qualifier


def is_empty_group(code: str, name: str) -> bool:
    return not code or set(code) == {"0"} or name in MISSING

