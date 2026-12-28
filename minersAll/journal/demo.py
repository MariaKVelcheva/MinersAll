"""Temporary demo accounts: one per visitor, already filled with two days.

Everything here is invented. Foods are found by their CIQUAL code, which stays
the same from one release of the table to the next, unlike their names.
"""
import logging
from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from django.utils.crypto import get_random_string

from minersAll.accounts.models import HealthUser
from minersAll.foods.models import Food
from minersAll.journal.models import FoodLog
from minersAll.nutrients.models import Nutrient
from minersAll.supplements.models import Product, ProductIngredient, SupplementLog

logger = logging.getLogger(__name__)

LIFETIME = timedelta(hours=24)
MAX_ACCOUNTS = 200

PROFILE = {
    "date_of_birth": date(1992, 6, 15),
    "sex": "F",
    "activity_level": HealthUser.ActivityLevel.MODERATE,
}

# (CIQUAL code, grams), in the order of the day. First today, then yesterday.
DAYS = [
    [
        (32140, 70),   # Oat flakes
        (19042, 200),  # Milk, semi-skimmed, pasteurised
        (13005, 120),  # Banana
        (18004, 200),  # Coffee
        (20587, 250),  # Green lentils, cooked
        (20009, 80),   # Carrot, raw
        (17270, 20),   # Olive oil
        (7110, 120),   # Wholemeal bread
        (13024, 80),   # Clementine
        (31074, 30),   # Dark chocolate, 70%
        (22010, 110),  # Eggs, hard-boiled
        (4003, 250),   # Potatoes, boiled
    ],
    [
        (7110, 150),   # Wholemeal bread
        (12110, 40),   # Comté cheese
        (18004, 200),  # Coffee
        (13034, 150),  # Orange
        (26230, 130),  # Salmon, baked
        (4003, 300),   # Potatoes, boiled
        (20302, 150),  # Broccoli, cooked
        (17270, 20),   # Olive oil
        (19593, 125),  # Yogurt, plain
        (13005, 120),  # Banana
        (15000, 30),   # Almonds
    ],
]

# (name, dose unit, {nutrient code: amount per unit}): chosen to show pairs that
# compete and help, and a limit that only counts supplements (magnesium).
PRODUCTS = [
    ("Iron with vitamin C", Product.DoseUnit.TABLET, {"iron": 14, "vitamin_c": 80}),
    ("Calcium with vitamin D", Product.DoseUnit.TABLET, {"calcium": 400, "vitamin_d": 10}),
    ("Magnesium", Product.DoseUnit.CAPSULE, {"magnesium": 300}),
]


def delete_old_demos():
    """Delete expired demo accounts, and the oldest ones if there are too many."""
    demos = HealthUser.objects.filter(is_demo=True)
    demos.filter(date_joined__lt=timezone.now() - LIFETIME).delete()
    extra = demos.order_by("-date_joined").values_list("pk", flat=True)[MAX_ACCOUNTS - 1:]
    demos.filter(pk__in=list(extra)).delete()


@transaction.atomic
def create_demo_user():
    name = f"demo-{get_random_string(8, 'abcdefghjkmnpqrstuvwxyz23456789')}"
    # No password: the only way in is the session opened by the demo button.
    user = HealthUser.objects.create_user(name, f"{name}@demo.invalid", None, is_demo=True, **PROFILE)
    today = timezone.localdate()
    add_foods(user, today)
    add_supplements(user, today)
    return user


def add_foods(user, today):
    codes = {code for day in DAYS for code, _ in day}
    foods = Food.objects.in_bulk(codes, field_name="ciqual_code")
    if missing := codes - foods.keys():
        logger.warning("Demo foods missing from the food table: %s", sorted(missing))
    FoodLog.objects.bulk_create(
        FoodLog(user=user, food=foods[code], grams=grams, eaten_on=today - timedelta(days=days_ago))
        for days_ago, day in enumerate(DAYS)
        for code, grams in day
        if code in foods
    )


def add_supplements(user, today):
    nutrients = {nutrient.code: nutrient for nutrient in Nutrient.objects.all()}
    for name, dose_unit, ingredients in PRODUCTS:
        product = Product.objects.create(name=name, dose_unit=dose_unit, owner=user)
        ProductIngredient.objects.bulk_create(
            ProductIngredient(product=product, nutrient=nutrients[code], amount_per_unit=Decimal(amount))
            for code, amount in ingredients.items()
        )
        SupplementLog.objects.create(user=user, product=product, units=1, taken_on=today)

