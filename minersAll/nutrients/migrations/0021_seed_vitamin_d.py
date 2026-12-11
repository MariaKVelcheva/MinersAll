from decimal import Decimal

from django.db import migrations

SOURCES = {
    "drv_summary": (
        "Dietary Reference Values for nutrients: Summary report",
        2017,
        "https://www.efsa.europa.eu/en/supporting/pub/e15121",
    ),
    "vitamin_d_ul": (
        "Scientific opinion on the tolerable upper intake level for vitamin D",
        2023,
        "https://doi.org/10.2903/j.efsa.2023.8145",
    ),
}

# Vitamins have no atomic number; display_order continues the scheme of 0014
# (A = 30, E = 32, K = 33): D = 31.
#
# Requirement rows: (sex, age_min, age_max, condition, amount)
# Upper limit rows: (age_min, age_max, amount), all total intake ("all").
VITAMINS = {
    # Adequate intake in µg, the same from 11 years, in pregnancy and in lactation.
    # It assumes minimal vitamin D synthesis in the skin: with sun exposure the
    # need from food is lower, or even zero.
    "vitamin_d": {
        "nutrient": ("Vitamin D", "D", "ug", 31),
        "value_type": "ai",
        "requirements": [
            ("", 11, None, None, "15"),
        ],
        # EFSA UL (2023): the same for adolescents from 11 years and adults,
        # pregnancy and lactation included.
        "upper_limits": [
            (11, None, "100"),
        ],
    },
}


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

    conditions = {condition.code: condition for condition in Condition.objects.all()}

    for code, data in VITAMINS.items():
        name, symbol, unit, order = data["nutrient"]
        vitamin, _ = Nutrient.objects.update_or_create(
            code=code,
            defaults={
                "name": name,
                "symbol": symbol,
                "kind": "vitamin",
                "unit": unit,
                "atomic_number": None,
                "display_order": order,
            },
        )

        for sex, age_min, age_max, condition, amount in data["requirements"]:
            NutrientRequirement.objects.create(
                nutrient=vitamin,
                sex=sex,
                age_min=age_min,
                age_max=age_max,
                condition=conditions[condition] if condition else None,
                value_type=data["value_type"],
                basis="per_day",
                amount=Decimal(amount),
                source=sources["drv_summary"],
            )

        for age_min, age_max, amount in data["upper_limits"]:
            UpperLimit.objects.create(
                nutrient=vitamin,
                age_min=age_min,
                age_max=age_max,
                limit_type="ul",
                applies_to="all",
                amount=Decimal(amount),
                source=sources["vitamin_d_ul"],
            )


def unseed(apps, schema_editor):
    Source = apps.get_model("nutrients", "Source")
    Nutrient = apps.get_model("nutrients", "Nutrient")

    Nutrient.objects.filter(code__in=VITAMINS).delete()
    # Sources are shared between nutrients: only remove the ones nothing uses any more.
    Source.objects.filter(
        url__in=[url for _, _, url in SOURCES.values()],
        nutrientrequirement_rows__isnull=True,
        upperlimit_rows__isnull=True,
        energyrequirement_rows__isnull=True,
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("nutrients", "0020_seed_more_vitamins"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]

