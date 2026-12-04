from decimal import Decimal

from django.db import migrations

SOURCES = {
    "energy": (
        "Scientific Opinion on Dietary Reference Values for energy",
        2013,
        "https://www.efsa.europa.eu/en/efsajournal/pub/3005",
    ),
    "iron": (
        "Scientific Opinion on Dietary Reference Values for iron",
        2015,
        "https://www.efsa.europa.eu/en/efsajournal/pub/4254",
    ),
    "iron_limit": (
        "Scientific opinion on the tolerable upper intake level for iron",
        2024,
        "https://www.efsa.europa.eu/en/efsajournal/pub/8819",
    ),
    "calcium": (
        "Dietary Reference Values for nutrients: Summary report",
        2017,
        "https://www.efsa.europa.eu/en/supporting/pub/e15121",
    ),
    "calcium_limit": (
        "Scientific Opinion on the Tolerable Upper Intake Level of calcium",
        2012,
        "https://doi.org/10.2903/j.efsa.2012.2814",
    ),
    "thiamin": (
        "Dietary reference values for thiamin",
        2016,
        "https://www.efsa.europa.eu/en/efsajournal/pub/4653",
    ),
}

NUTRIENTS = [
    ("calcium", "Calcium", "Ca", "mineral", "mg", 20, 20),
    ("iron", "Iron", "Fe", "mineral", "mg", 26, 26),
    ("thiamin", "Thiamin", "B1", "vitamin", "mg", None, 1),
]

REQUIREMENTS = [
    ("iron", "M", 12, 17, None, "pri", "per_day", "11", "iron"),
    ("iron", "F", 12, 17, None, "pri", "per_day", "13", "iron"),
    ("iron", "M", 18, None, None, "pri", "per_day", "11", "iron"),
    ("iron", "F", 18, None, None, "pri", "per_day", "16", "iron"),
    ("iron", "F", 18, None, "postmenopausal", "pri", "per_day", "11", "iron"),
    ("calcium", "", 11, 17, None, "pri", "per_day", "1150", "calcium"),
    ("calcium", "", 18, 24, None, "pri", "per_day", "1000", "calcium"),
    ("calcium", "", 25, None, None, "pri", "per_day", "950", "calcium"),
    ("thiamin", "", 1, None, None, "pri", "per_mj", "0.1", "thiamin"),
]

UPPER_LIMITS = [
    ("iron", "", 15, 17, "safe", "all", "35", "iron_limit"),
    ("iron", "", 18, None, "safe", "all", "40", "iron_limit"),
    ("calcium", "", 18, None, "ul", "all", "2500", "calcium_limit"),
]

ENERGY = {
    (15, 15): {"M": ("11.3", "12.7", "14.1", None), "F": ("9.3", "10.5", "11.7", None)},
    (16, 16): {"M": ("11.9", "13.4", "14.9", None), "F": ("9.5", "10.6", "11.8", None)},
    (17, 17): {"M": ("12.3", "13.8", "15.4", None), "F": ("9.5", "10.7", "11.9", None)},
    (18, 29): {"M": ("9.8", "11.2", "12.6", "14.0"), "F": ("7.9", "9.0", "10.1", "11.2")},
    (30, 39): {"M": ("9.5", "10.8", "12.2", "13.5"), "F": ("7.6", "8.7", "9.8", "10.8")},
    (40, 49): {"M": ("9.3", "10.7", "12.0", "13.4"), "F": ("7.5", "8.6", "9.7", "10.7")},
    (50, 59): {"M": ("9.2", "10.5", "11.9", "13.2"), "F": ("7.5", "8.5", "9.6", "10.7")},
    (60, 69): {"M": ("8.4", "9.6", "10.9", "12.1"), "F": ("6.8", "7.8", "8.8", "9.7")},
    (70, 79): {"M": ("8.3", "9.5", "10.7", "11.9"), "F": ("6.8", "7.7", "8.7", "9.6")},
}

PAL_COLUMNS = ("1.4", "1.6", "1.8", "2.0")


def seed(apps, schema_editor):
    Source = apps.get_model("nutrients", "Source")
    Nutrient = apps.get_model("nutrients", "Nutrient")
    NutrientRequirement = apps.get_model("nutrients", "NutrientRequirement")
    UpperLimit = apps.get_model("nutrients", "UpperLimit")
    EnergyRequirement = apps.get_model("nutrients", "EnergyRequirement")
    Condition = apps.get_model("accounts", "Condition")

    sources = {}
    for key, (title, year, url) in SOURCES.items():
        sources[key], _ = Source.objects.get_or_create(
            url=url,
            defaults={"title": title, "year": year},
        )

    nutrients = {}
    for code, name, symbol, kind, unit, atomic_number, order in NUTRIENTS:
        nutrients[code], _ = Nutrient.objects.update_or_create(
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

    for nutrient, sex, age_min, age_max, condition, value_type, basis, amount, source in REQUIREMENTS:
        NutrientRequirement.objects.create(
            nutrient=nutrients[nutrient],
            sex=sex,
            age_min=age_min,
            age_max=age_max,
            condition=conditions[condition] if condition else None,
            value_type=value_type,
            basis=basis,
            amount=Decimal(amount),
            source=sources[source],
        )

    for nutrient, sex, age_min, age_max, limit_type, applies_to, amount, source in UPPER_LIMITS:
        UpperLimit.objects.create(
            nutrient=nutrients[nutrient],
            sex=sex,
            age_min=age_min,
            age_max=age_max,
            limit_type=limit_type,
            applies_to=applies_to,
            amount=Decimal(amount),
            source=sources[source],
        )

    for (age_min, age_max), by_sex in ENERGY.items():
        for sex, values in by_sex.items():
            for pal, mj in zip(PAL_COLUMNS, values):
                if mj is None:
                    continue
                EnergyRequirement.objects.create(
                    sex=sex,
                    age_min=age_min,
                    age_max=age_max,
                    pal=Decimal(pal),
                    mj_per_day=Decimal(mj),
                    source=sources["energy"],
                )


def unseed(apps, schema_editor):
    Source = apps.get_model("nutrients", "Source")
    Nutrient = apps.get_model("nutrients", "Nutrient")
    EnergyRequirement = apps.get_model("nutrients", "EnergyRequirement")

    urls = [url for _, _, url in SOURCES.values()]
    EnergyRequirement.objects.filter(source__url__in=urls).delete()
    Nutrient.objects.filter(code__in=[row[0] for row in NUTRIENTS]).delete()
    Source.objects.filter(url__in=urls).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_seed_conditions"),
        ("nutrients", "0002_upperlimit_limit_type"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]

