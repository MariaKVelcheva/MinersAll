from __future__ import annotations

from decimal import Decimal, InvalidOperation

from django import template
from django.utils.formats import number_format

register = template.Library()


@register.filter
def amount(value: Decimal | int | float | str | None) -> str:
    if value is None or value == "":
        return ""
    try:
        decimal_value = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError):
        return ""
    if not decimal_value.is_finite():
        return ""
    places = 0 if abs(decimal_value) >= 100 else 1 if abs(decimal_value) >= 10 else 2
    rounded = decimal_value.quantize(Decimal(1).scaleb(-places)).normalize()
    exponent = rounded.as_tuple().exponent
    decimals = max(-exponent, 0) if isinstance(exponent, int) else 0
    return number_format(rounded, decimal_pos=decimals)
