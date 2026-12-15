from decimal import Decimal, InvalidOperation
from django.utils.translation import gettext_lazy as _

from minersAll.foods.models import FoodNutrient

MISSING = {"", "-"}
LOWER_BOUNDS = {
    "niacin": _("tryptophan not counted"),
}
DATA_NOTES = {
    "vitamin_e": _("for some foods, CIQUAL's value may include other forms of vitamin E"),
}
TRACES = "traces"


class CiqualValueError(ValueError):
    pass


def clean_text(value):
    if value is None:
        return ""
    return " ".join(str(value).split())


def parse_value(raw):
    text = clean_text(raw)
    if text in MISSING:
        return None
    if text == TRACES:
        return None, FoodNutrient.Qualifier.TRACES

    qualifier = FoodNutrient.Qualifier.EXACT
    if text.startswith("<"):
        qualifier = FoodNutrient.Qualifier.LESS_THAN
        text = text[1:].strip()

    try:
        amount = Decimal(text.replace(",", "."))
    except InvalidOperation:
        raise CiqualValueError(f"Unexpected CIQUAL value: {raw!r}") from None
    return amount, qualifier


def is_empty_group(code, name):
    return not code or set(code) == {"0"} or name in MISSING

