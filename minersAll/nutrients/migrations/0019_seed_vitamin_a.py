from decimal import Decimal

from django.db import migrations

SOURCES = {
    "drv_summary": (
        "Dietary Reference Values for nutrients: Summary report",
        2017,
        "https://www.efsa.europa.eu/en/supporting/pub/e15121",
    ),
    "vitamin_a_ul": (
        "Scientific opinion on the tolerable upper intake level for preformed vitamin A and β-carotene",
        2024,
        "https://doi.org/10.2903/j.efsa.2024.8814",
    ),
}

# Vitamin A in retinol equivalents: 1 µg RE = 1 µg retinol, 6 µg β-carotene or
# 12 µg other provitamin A carotenoids. CIQUAL's "vitamin A activity" column
# uses the same definition.
VITAMIN_A = ("vitamin_a", "Vitamin A", "A", "vitamin", "ug_re", None, 30)

# Retinol (preformed vitamin A) is tracked as a component of vitamin A: the UL
# covers preformed vitamin A only, so it is compared with retinol, not with RE.
RETINOL = ("retinol", "Retinol", "Ret", "vitamin", "ug", None, 30)

# PRIs. Pregnancy and lactation differ from the women's 650.
REQUIREMENTS = [
    ("M", 15, None, None, "750"),
    ("F", 15, None, None, "650"),
    ("F", 18, None, "pregnant", "700"),
    ("F", 18, None, "breastfeeding", "1300"),
]

# EFSA UL (2024) for preformed vitamin A from all sources, food included.
# The adult value applies to pregnant, lactating and postmenopausal women too.
UPPER_LIMITS = [
    (15, 17, "2600"),
    (18, None, "3000"),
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

    nutrients = {}
    for code, name, symbol, kind, unit, atomic_number, order in (VITAMIN_A, RETINOL):
        nutrients[code], _ = Nutrient.objects.update_or_create(
            code=code,
            defaults={
                "name": name,
                "symbol": symbol,
                "kind": kind,
                "unit": unit,
                "atomic_number": atomic_number,
                "display_order": order,
                "component_of": nutrients.get("vitamin_a"),
            },
        )
    vitamin_a, retinol = nutrients["vitamin_a"], nutrients["retinol"]

    conditions = {condition.code: condition for condition in Condition.objects.all()}

    for sex, age_min, age_max, condition, amount in REQUIREMENTS:
        NutrientRequirement.objects.create(
            nutrient=vitamin_a,
            sex=sex,
            age_min=age_min,
            age_max=age_max,
            condition=conditions[condition] if condition else None,
            value_type="pri",
            basis="per_day",
            amount=Decimal(amount),
            source=sources["drv_summary"],
        )

    for age_min, age_max, amount in UPPER_LIMITS:
        UpperLimit.objects.create(
            nutrient=vitamin_a,
            age_min=age_min,
            age_max=age_max,
            limit_type="ul",
            applies_to="form",
            form_note="Preformed vitamin A (retinol and retinyl esters)",
            measured_on=retinol,
            amount=Decimal(amount),
            source=sources["vitamin_a_ul"],
        )


def unseed(apps, schema_editor):
    Source = apps.get_model("nutrients", "Source")
    Nutrient = apps.get_model("nutrients", "Nutrient")

    # Deleting vitamin A also deletes its limits and its component (retinol).
    Nutrient.objects.filter(code=VITAMIN_A[0]).delete()
    # Sources are shared between nutrients: only remove the ones nothing uses any more.
    Source.objects.filter(
        url__in=[url for _, _, url in SOURCES.values()],
        nutrientrequirement_rows__isnull=True,
        upperlimit_rows__isnull=True,
        energyrequirement_rows__isnull=True,
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("nutrients", "0018_components"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]

