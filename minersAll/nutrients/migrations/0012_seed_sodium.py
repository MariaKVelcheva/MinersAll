from decimal import Decimal

from django.db import migrations

SOURCES = {
    "sodium_drv": (
        "Dietary reference values for sodium",
        2019,
        "https://doi.org/10.2903/j.efsa.2019.5778",
    ),
}

NUTRIENT = ("sodium", "Sodium", "Na", "mineral", "mg", 11, 11)

# EFSA set no AR, PRI or AI: 2.0 g/day is a "safe and adequate intake" for
# everyone from 11 years, pregnancy and lactation included. It is both the
# amount to reach and the amount not to exceed, so it is seeded twice: as the
# target and as the limit. No UL: EFSA found no adequate data to set one.
REQUIREMENTS = [
    ("", 11, None, None, "2000"),
]

UPPER_LIMITS = [
    (11, None, "2000"),
]


def seed(apps, schema_editor):
    Source = apps.get_model("nutrients", "Source")
    Nutrient = apps.get_model("nutrients", "Nutrient")
    NutrientRequirement = apps.get_model("nutrients", "NutrientRequirement")
    UpperLimit = apps.get_model("nutrients", "UpperLimit")
    Condition = apps.get_model("accounts", "Condition")

    sources = {}
    for key, (title, year, url) in SOURCES.items():
        sources[key], _ = Source.objects.get_or_create(
            url=url,
            defaults={"title": title, "year": year},
        )

    code, name, symbol, kind, unit, atomic_number, order = NUTRIENT
    sodium, _ = Nutrient.objects.update_or_create(
        code=code,
        defaults={
            "name": name,
            "symbol": symbol,
            "kind": kind,
            "unit": unit,
            "atomic_number": atomic_number,
            "display_order": order,
        },
    )

    conditions = {condition.code: condition for condition in Condition.objects.all()}

    for sex, age_min, age_max, condition, amount in REQUIREMENTS:
        NutrientRequirement.objects.create(
            nutrient=sodium,
            sex=sex,
            age_min=age_min,
            age_max=age_max,
            condition=conditions[condition] if condition else None,
            value_type="sai",
            basis="per_day",
            amount=Decimal(amount),
            source=sources["sodium_drv"],
        )

    for age_min, age_max, amount in UPPER_LIMITS:
        UpperLimit.objects.create(
            nutrient=sodium,
            age_min=age_min,
            age_max=age_max,
            limit_type="sai",
            applies_to="all",
            amount=Decimal(amount),
            source=sources["sodium_drv"],
        )


def unseed(apps, schema_editor):
    Source = apps.get_model("nutrients", "Source")
    Nutrient = apps.get_model("nutrients", "Nutrient")

    Nutrient.objects.filter(code=NUTRIENT[0]).delete()
    # Sources are shared between nutrients: only remove the ones nothing uses any more.
    Source.objects.filter(
        url__in=[url for _, _, url in SOURCES.values()],
        nutrientrequirement_rows__isnull=True,
        upperlimit_rows__isnull=True,
        energyrequirement_rows__isnull=True,
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("nutrients", "0011_safe_and_adequate_intake"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]

