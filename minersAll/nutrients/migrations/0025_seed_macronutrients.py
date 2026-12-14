from decimal import Decimal

from django.db import migrations

SOURCES = {
    "protein": (
        "Scientific Opinion on Dietary Reference Values for protein",
        2012,
        "https://doi.org/10.2903/j.efsa.2012.2557",
    ),
    "carbohydrates": (
        "Scientific Opinion on Dietary Reference Values for carbohydrates and dietary fibre",
        2010,
        "https://doi.org/10.2903/j.efsa.2010.1462",
    ),
    "fats": (
        "Scientific Opinion on Dietary Reference Values for fats, including saturated fatty acids, "
        "polyunsaturated fatty acids, monounsaturated fatty acids, trans fatty acids, and cholesterol",
        2010,
        "https://doi.org/10.2903/j.efsa.2010.1461",
    ),
}

# (code, name, symbol, kind, unit, display order)
# Energy is a row too, so the import and the daily sums treat it like any
# nutrient, but it never gets a tile.
NUTRIENTS = [
    ("energy", "Energy", "En", "energy", "kj", 0),
    ("protein", "Protein", "Pro", "macro", "g", 1),
    ("carbohydrate", "Carbohydrates", "Carb", "macro", "g", 2),
    ("fat", "Fat", "Fat", "macro", "g", 3),
    ("fibre", "Fibre", "Fib", "macro", "g", 4),
    ("sugars", "Sugars", "Sug", "macro", "g", 5),
]

# Rows: (nutrient, sex, age_min, age_max, condition, value type, basis, amount, source)
#
# Protein: EFSA's PRI is 0.83 g/kg body weight/day for adults (more per kg for
# teenagers). The app stores no body weight, so these are EFSA's own g/day
# values at reference body weights (protein opinion, Table 12). Teenagers have
# one row per year, as in the table. Women over 60 get more than younger women:
# same g/kg, heavier median body weight.
# Pregnancy adds 1, 9 and 28 g/day by trimester: the app uses the third
# trimester, as for energy. Breastfeeding adds 19 g/day for the first six
# months, 13 g/day after: the app uses 19. Both are added to the PRI of
# non-pregnant women, so each age group gets its own condition row.
#
# Fibre: an AI of 25 g/day for adults. Under 18, EFSA's AI is 2 g per MJ of
# energy, so it follows the energy need like thiamin and niacin.
REQUIREMENTS = [
    ("protein", "M", 15, 15, None, "pri", "per_day", "52", "protein"),
    ("protein", "F", 15, 15, None, "pri", "per_day", "46", "protein"),
    ("protein", "M", 16, 16, None, "pri", "per_day", "56", "protein"),
    ("protein", "F", 16, 16, None, "pri", "per_day", "47", "protein"),
    ("protein", "M", 17, 17, None, "pri", "per_day", "58", "protein"),
    ("protein", "F", 17, 17, None, "pri", "per_day", "48", "protein"),
    ("protein", "M", 18, 59, None, "pri", "per_day", "62", "protein"),
    ("protein", "F", 18, 59, None, "pri", "per_day", "52", "protein"),
    ("protein", "M", 60, None, None, "pri", "per_day", "61", "protein"),
    ("protein", "F", 60, None, None, "pri", "per_day", "55", "protein"),
    ("protein", "F", 18, 59, "pregnant", "pri", "per_day", "80", "protein"),
    ("protein", "F", 60, None, "pregnant", "pri", "per_day", "83", "protein"),
    ("protein", "F", 18, 59, "breastfeeding", "pri", "per_day", "71", "protein"),
    ("protein", "F", 60, None, "breastfeeding", "pri", "per_day", "74", "protein"),
    ("fibre", "", 15, 17, None, "ai", "per_mj", "2", "carbohydrates"),
    ("fibre", "", 18, None, None, "ai", "per_day", "25", "carbohydrates"),
]

# Reference intake ranges, in % of the energy eaten:
# (nutrient, age_min, age_max, min %, max %, source).
# Carbohydrates: 45-60 % for adults and children over one year.
# Fat: 20-35 % for everyone except infants and children under three.
# Sugars have no row and no requirement: EFSA gives no number.
INTAKE_RANGES = [
    ("carbohydrate", 15, None, 45, 60, "carbohydrates"),
    ("fat", 15, None, 20, 35, "fats"),
]


def seed(apps, schema_editor):
    Source = apps.get_model("nutrients", "Source")
    Nutrient = apps.get_model("nutrients", "Nutrient")
    NutrientRequirement = apps.get_model("nutrients", "NutrientRequirement")
    IntakeRange = apps.get_model("nutrients", "IntakeRange")
    Condition = apps.get_model("accounts", "Condition")

    sources = {}
    for key, (title, year, url) in SOURCES.items():
        sources[key], _ = Source.objects.get_or_create(
            url=url,
            defaults={"title": title, "year": year},
        )

    nutrients = {}
    for code, name, symbol, kind, unit, order in NUTRIENTS:
        nutrients[code], _ = Nutrient.objects.update_or_create(
            code=code,
            defaults={
                "name": name,
                "symbol": symbol,
                "kind": kind,
                "unit": unit,
                "display_order": order,
            },
        )

    conditions = {condition.code: condition for condition in Condition.objects.all()}

    for code, sex, age_min, age_max, condition, value_type, basis, amount, source in REQUIREMENTS:
        NutrientRequirement.objects.create(
            nutrient=nutrients[code],
            sex=sex,
            age_min=age_min,
            age_max=age_max,
            condition=conditions[condition] if condition else None,
            value_type=value_type,
            basis=basis,
            amount=Decimal(amount),
            source=sources[source],
        )

    for code, age_min, age_max, min_percent, max_percent, source in INTAKE_RANGES:
        IntakeRange.objects.create(
            nutrient=nutrients[code],
            age_min=age_min,
            age_max=age_max,
            min_percent=min_percent,
            max_percent=max_percent,
            source=sources[source],
        )


def unseed(apps, schema_editor):
    Source = apps.get_model("nutrients", "Source")
    Nutrient = apps.get_model("nutrients", "Nutrient")

    Nutrient.objects.filter(code__in=[code for code, *_ in NUTRIENTS]).delete()
    # Sources can be shared: only remove the ones nothing uses any more.
    Source.objects.filter(
        url__in=[url for _, _, url in SOURCES.values()],
        nutrientrequirement_rows__isnull=True,
        upperlimit_rows__isnull=True,
        energyrequirement_rows__isnull=True,
        intakerange_rows__isnull=True,
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("nutrients", "0024_alter_nutrient_kind_alter_nutrient_unit_intakerange"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]

