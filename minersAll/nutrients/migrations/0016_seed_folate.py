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

NUTRIENT = ("folate", "Folate", "B9", "vitamin", "ug_dfe", None, 9)

# In dietary folate equivalents (DFE), which count folic acid from fortified
# foods and supplements 1.7 times, because it is absorbed better than natural
# folate. CIQUAL gives food values directly in DFE.
# Rows: (sex, age_min, age_max, condition, value type, amount). The PRI is the
# same for both sexes from 15 years; pregnancy has an AI, lactation a PRI.
REQUIREMENTS = [
    ("", 15, None, None, "pri", "330"),
    ("F", 18, None, "pregnant", "ai", "600"),
    ("F", 18, None, "breastfeeding", "pri", "500"),
]

# EFSA UL (2023), pregnancy and lactation included. It covers only folic acid
# and the authorised methylfolate salts added to foods or taken as supplements,
# not folate naturally present in food: never compared with food.
UPPER_LIMITS = [
    (15, 17, "800"),
    (18, None, "1000"),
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
    folate, _ = Nutrient.objects.update_or_create(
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

    for sex, age_min, age_max, condition, value_type, amount in REQUIREMENTS:
        NutrientRequirement.objects.create(
            nutrient=folate,
            sex=sex,
            age_min=age_min,
            age_max=age_max,
            condition=conditions[condition] if condition else None,
            value_type=value_type,
            basis="per_day",
            amount=Decimal(amount),
            source=sources["drv_summary"],
        )

    for age_min, age_max, amount in UPPER_LIMITS:
        UpperLimit.objects.create(
            nutrient=folate,
            age_min=age_min,
            age_max=age_max,
            limit_type="ul",
            applies_to="added",
            form_note="Folic acid and authorised methylfolate salts",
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
        ("nutrients", "0015_seed_niacin"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]

