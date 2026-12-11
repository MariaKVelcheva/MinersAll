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

# Vitamins have no atomic number; display_order continues the scheme of 0014
# (B number, then C = 20, A = 30, E = 32): B5 = 5, K = 33.
#
# Requirement rows: (sex, age_min, age_max, condition, amount)
# All adequate intakes (AI). No upper limits: EFSA found no adequate data.
VITAMINS = {
    # Phylloquinone (vitamin K1) only: EFSA found the evidence on menaquinones
    # (K2) insufficient. The adult AI also applies in pregnancy and lactation.
    "vitamin_k": {
        "nutrient": ("Vitamin K", "K", "ug", 33),
        "value_type": "ai",
        "requirements": [
            ("", 15, 17, None, "65"),
            ("", 18, None, None, "70"),
        ],
        "upper_limits": [],
    },
    # Same AI from 11 years and in pregnancy; higher in lactation (breast milk losses).
    "pantothenic_acid": {
        "nutrient": ("Pantothenic acid", "B5", "mg", 5),
        "value_type": "ai",
        "requirements": [
            ("", 11, None, None, "5"),
            ("F", 18, None, "breastfeeding", "7"),
        ],
        "upper_limits": [],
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
                source=sources["ul_summary"],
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
        ("nutrients", "0019_seed_vitamin_a"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]

