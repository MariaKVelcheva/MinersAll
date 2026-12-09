from decimal import Decimal

from django.db import migrations

SOURCES = {
    "drv_summary": (
        "Dietary Reference Values for nutrients: Summary report",
        2017,
        "https://www.efsa.europa.eu/en/supporting/pub/e15121",
    ),
    "ul_summary": (
        "Overview on Tolerable Upper Intake Levels as derived by the Scientific Committee "
        "on Food (SCF) and the EFSA Panel on Dietetic Products, Nutrition and Allergies (NDA)",
        2025,
        "https://www.efsa.europa.eu/sites/default/files/2024-05/ul-summary-report.pdf",
    ),
}

NUTRIENT = ("manganese", "Manganese", "Mn", "mineral", "mg", 25, 25)

# Adequate intakes (AI), same for both sexes from 15 years; the adult AI also
# applies in pregnancy and lactation.
REQUIREMENTS = [
    ("", 15, None, None, "3"),
]

# EFSA safe level of intake (2023), total intake from all sources, pregnancy
# and lactation included. Not a UL: no threshold for harm could be identified.
UPPER_LIMITS = [
    (14, 17, "7"),
    (18, None, "8"),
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
    manganese, _ = Nutrient.objects.update_or_create(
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
            nutrient=manganese,
            sex=sex,
            age_min=age_min,
            age_max=age_max,
            condition=conditions[condition] if condition else None,
            value_type="ai",
            basis="per_day",
            amount=Decimal(amount),
            source=sources["drv_summary"],
        )

    for age_min, age_max, amount in UPPER_LIMITS:
        UpperLimit.objects.create(
            nutrient=manganese,
            age_min=age_min,
            age_max=age_max,
            limit_type="safe",
            applies_to="all",
            amount=Decimal(amount),
            source=sources["ul_summary"],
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
        ("nutrients", "0012_seed_sodium"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]

