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

# Vitamins have no atomic number. display_order follows the B number, then
# C, then the fat-soluble vitamins: B1 = 1 (thiamin, already seeded), B2 = 2,
# B6 = 6, B12 = 12, C = 20, E = 32.
#
# Requirement rows: (sex, age_min, age_max, condition, amount)
# Upper limit rows: (age_min, age_max, amount), all total intake ("all").
VITAMINS = {
    # PRIs. Pregnancy and lactation are EFSA's additions to the PRI of
    # non-pregnant women: 95 + 10 and 95 + 60. No UL: no adequate data.
    "vitamin_c": {
        "nutrient": ("Vitamin C", "C", "mg", 20),
        "value_type": "pri",
        "requirements": [
            ("M", 15, 17, None, "100"),
            ("F", 15, 17, None, "90"),
            ("M", 18, None, None, "110"),
            ("F", 18, None, None, "95"),
            ("F", 18, None, "pregnant", "105"),
            ("F", 18, None, "breastfeeding", "155"),
        ],
        "upper_limits": [],
    },
    # PRIs, same for both sexes from 15 years. No UL: no adequate data.
    "riboflavin": {
        "nutrient": ("Riboflavin", "B2", "mg", 2),
        "value_type": "pri",
        "requirements": [
            ("", 15, None, None, "1.6"),
            ("F", 18, None, "pregnant", "1.9"),
            ("F", 18, None, "breastfeeding", "2.0"),
        ],
        "upper_limits": [],
    },
    # PRIs. Lactation (1.7) differs from the women's 1.6, so it gets its own row.
    "vitamin_b6": {
        "nutrient": ("Vitamin B6", "B6", "mg", 6),
        "value_type": "pri",
        "requirements": [
            ("M", 15, None, None, "1.7"),
            ("F", 15, None, None, "1.6"),
            ("F", 18, None, "pregnant", "1.8"),
            ("F", 18, None, "breastfeeding", "1.7"),
        ],
        # EFSA UL (2023), pregnancy and lactation included.
        "upper_limits": [
            (15, 17, "10.7"),
            (18, None, "12"),
        ],
    },
    # Adequate intakes in µg. No UL: no defined adverse effects.
    "vitamin_b12": {
        "nutrient": ("Vitamin B12", "B12", "ug", 12),
        "value_type": "ai",
        "requirements": [
            ("", 15, None, None, "4"),
            ("F", 18, None, "pregnant", "4.5"),
            ("F", 18, None, "breastfeeding", "5"),
        ],
        "upper_limits": [],
    },
    # Adequate intakes of alpha-tocopherol, unchanged in pregnancy and lactation.
    "vitamin_e": {
        "nutrient": ("Vitamin E", "E", "mg", 32),
        "value_type": "ai",
        "requirements": [
            ("M", 10, None, None, "13"),
            ("F", 10, None, None, "11"),
        ],
        # SCF UL; the adult value also covers pregnancy and lactation.
        # EFSA notes that a review of this UL is ongoing.
        "upper_limits": [
            (15, 17, "260"),
            (18, None, "300"),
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
        ("nutrients", "0013_seed_manganese"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]

