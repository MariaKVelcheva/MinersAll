from decimal import Decimal

from django import template
from django.utils.formats import number_format

register = template.Library()


@register.filter
def amount(value):
    if value is None or value == "":
        return ""
    value = Decimal(value)
    places = 0 if abs(value) >= 100 else 1 if abs(value) >= 10 else 2
    rounded = value.quantize(Decimal(1).scaleb(-places)).normalize()
    decimals = max(-rounded.as_tuple().exponent, 0)
    return number_format(rounded, decimal_pos=decimals)
