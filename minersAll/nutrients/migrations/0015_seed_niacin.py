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

NUTRIENT = ("niacin", "Niacin", "B3", "vitamin", "mg_ne", None, 3)

# PRI per MJ of energy, in niacin equivalents (1 mg NE = 1 mg niacin or 60 mg
# tryptophan). EFSA applies the same value to everyone from 7 months, pregnancy
# and lactation included. Food data (CIQUAL) has niacin but no tryptophan, so
# what users log is a lower bound of their NE intake.
REQUIREMENTS = [
    ("", 1, None, None, "1.6"),
]

# SCF ULs, one per chemical form, for supplements and fortified foods: never
# compared with food. The SCF found inadequate data for pregnancy and lactation;
# the adult rows apply to everyone 18+ until supplements are designed.
UPPER_LIMITS = [
    (15, 17, "8", "nicotinic acid"),
    (18, None, "10", "nicotinic acid"),
    (15, 17, "700", "nicotinamide"),
    (18, None, "900", "nicotinamide"),
]


def seed(apps, schema_editor):
    Source = apps.get_model("nutrients", "Source")
    Nutrient = apps.get_model("nutrients", "Nutrient")
    NutrientRequirement = apps.get_model("nutrients", "NutrientRequirement")
    UpperLimit = apps.get_model("nutrients", "UpperLimit")

    sources = {}
    for key, (title, year, url) in SOURCES.items():
        sources[key], _ = Source.objects.get_or_create(
            url=url,
            defaults={"title": title, "year": year},
        )

    code, name, symbol, kind, unit, atomic_number, order = NUTRIENT
    niacin, _ = Nutrient.objects.update_or_create(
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

    for sex, age_min, age_max, condition, amount in REQUIREMENTS:
        NutrientRequirement.objects.create(
            nutrient=niacin,
            sex=sex,
            age_min=age_min,
            age_max=age_max,
            value_type="pri",
            basis="per_mj",
            amount=Decimal(amount),
            source=sources["drv_summary"],
        )

    for age_min, age_max, amount, form in UPPER_LIMITS:
        UpperLimit.objects.create(
            nutrient=niacin,
            age_min=age_min,
            age_max=age_max,
            limit_type="ul",
            applies_to="form",
            form_note=form,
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
        ("nutrients", "0014_seed_simple_vitamins"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]

