from decimal import Decimal

from django.db import migrations

SOURCES = {
    "drv_summary": (
        "Dietary Reference Values for nutrients: Summary report",
        2017,
        "https://www.efsa.europa.eu/en/supporting/pub/e15121",
    ),
}

NUTRIENT = ("potassium", "Potassium", "K", "mineral", "mg", 19, 19)


REQUIREMENTS = [
    ("", 15, None, None, "3500"),
    ("F", 18, None, "breastfeeding", "4000"),
]


def seed(apps, schema_editor):
    Source = apps.get_model("nutrients", "Source")
    Nutrient = apps.get_model("nutrients", "Nutrient")
    NutrientRequirement = apps.get_model("nutrients", "NutrientRequirement")
    Condition = apps.get_model("accounts", "Condition")

    sources = {}
    for key, (title, year, url) in SOURCES.items():
        sources[key], _ = Source.objects.get_or_create(
            url=url,
            defaults={"title": title, "year": year},
        )

    code, name, symbol, kind, unit, atomic_number, order = NUTRIENT
    potassium, _ = Nutrient.objects.update_or_create(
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
            nutrient=potassium,
            sex=sex,
            age_min=age_min,
            age_max=age_max,
            condition=conditions[condition] if condition else None,
            value_type="ai",
            basis="per_day",
            amount=Decimal(amount),
            source=sources["drv_summary"],
        )


def unseed(apps, schema_editor):
    Source = apps.get_model("nutrients", "Source")
    Nutrient = apps.get_model("nutrients", "Nutrient")

    Nutrient.objects.filter(code=NUTRIENT[0]).delete()
    Source.objects.filter(
        url__in=[url for _, _, url in SOURCES.values()],
        nutrientrequirement_rows__isnull=True,
        upperlimit_rows__isnull=True,
        energyrequirement_rows__isnull=True,
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("nutrients", "0005_seed_magnesium"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]

