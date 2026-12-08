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

NUTRIENT = ("magnesium", "Magnesium", "Mg", "mineral", "mg", 12, 12)


REQUIREMENTS = [
    ("M", 10, 17, "300"),
    ("F", 10, 17, "250"),
    ("M", 18, None, "350"),
    ("F", 18, None, "300"),
]

UPPER_LIMIT = (4, None, "250", "Readily dissociable salts and compounds such as magnesium oxide")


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
    magnesium, _ = Nutrient.objects.update_or_create(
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

    for sex, age_min, age_max, amount in REQUIREMENTS:
        NutrientRequirement.objects.create(
            nutrient=magnesium,
            sex=sex,
            age_min=age_min,
            age_max=age_max,
            value_type="ai",
            basis="per_day",
            amount=Decimal(amount),
            source=sources["drv_summary"],
        )

    age_min, age_max, amount, form_note = UPPER_LIMIT
    UpperLimit.objects.create(
        nutrient=magnesium,
        age_min=age_min,
        age_max=age_max,
        limit_type="ul",
        applies_to="added",
        form_note=form_note,
        amount=Decimal(amount),
        source=sources["ul_summary"],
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
        ("nutrients", "0004_seed_zinc"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]

