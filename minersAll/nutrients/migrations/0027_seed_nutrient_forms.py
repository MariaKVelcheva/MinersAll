from decimal import Decimal

from django.db import migrations

SOURCES = {
    "folate": (
        "Scientific Opinion on Dietary Reference Values for folate",
        2014,
        "https://doi.org/10.2903/j.efsa.2014.3893",
    ),
    "methylfolate": (
        "Conversion of calcium-L-methylfolate and (6S)-5-methyltetrahydrofolic acid "
        "glucosamine salt into dietary folate equivalents",
        2022,
        "https://doi.org/10.2903/j.efsa.2022.7452",
    ),
    "niacin": (
        "Scientific Opinion on Dietary Reference Values for niacin",
        2014,
        "https://doi.org/10.2903/j.efsa.2014.3759",
    ),
    "vitamin_a": (
        "Scientific Opinion on Dietary Reference Values for vitamin A",
        2015,
        "https://doi.org/10.2903/j.efsa.2015.4028",
    ),
}

# (code, nutrient, name, factor, component, source)
#
# Folate: 1 µg folic acid = 1.7 µg DFE (EFSA 2014). Methylfolate (5-MTHF salts)
# uses the same factor below 400 µg/day (EFSA 2022). EFSA proposes 2 at
# 400 µg/day and above: the app uses 1.7 throughout (see the backlog).
# Niacin: both forms count one to one toward niacin (EFSA 2014), but each has
# its own upper limit.
# Vitamin A: EU labels give vitamin A in µg RE, so both forms count one to one
# from the label. Only preformed vitamin A also counts toward retinol, the
# hidden component the upper limit is measured on.
FORMS = [
    ("folic_acid", "folate", "Folic acid", "1.7", None, "folate"),
    ("methylfolate", "folate", "Methylfolate (5-MTHF salts)", "1.7", None, "methylfolate"),
    ("nicotinic_acid", "niacin", "Nicotinic acid", "1", None, "niacin"),
    ("nicotinamide", "niacin", "Nicotinamide", "1", None, "niacin"),
    ("preformed_vitamin_a", "vitamin_a", "Preformed vitamin A (retinol, retinyl esters)", "1", "retinol", "vitamin_a"),
    ("beta_carotene", "vitamin_a", "Beta-carotene", "1", None, "vitamin_a"),
]

# Limits on one form, matched once by their old free-text note.
FORM_LIMITS = {
    "nicotinic acid": "nicotinic_acid",
    "nicotinamide": "nicotinamide",
}


def seed(apps, schema_editor):
    Source = apps.get_model("nutrients", "Source")
    Nutrient = apps.get_model("nutrients", "Nutrient")
    NutrientForm = apps.get_model("nutrients", "NutrientForm")
    UpperLimit = apps.get_model("nutrients", "UpperLimit")

    sources = {}
    for key, (title, year, url) in SOURCES.items():
        sources[key], _ = Source.objects.get_or_create(
            url=url,
            defaults={"title": title, "year": year},
        )

    nutrients = {nutrient.code: nutrient for nutrient in Nutrient.objects.all()}
    forms = {}
    for code, nutrient, name, factor, component, source in FORMS:
        forms[code] = NutrientForm.objects.create(
            code=code,
            nutrient=nutrients[nutrient],
            name=name,
            factor=Decimal(factor),
            component=nutrients[component] if component else None,
            source=sources[source],
        )

    for form_note, code in FORM_LIMITS.items():
        updated = UpperLimit.objects.filter(
            nutrient__code="niacin", applies_to="form", form_note=form_note,
        ).update(form=forms[code])
        if not updated:
            raise RuntimeError(f"No niacin limit found for {form_note!r}")


def unseed(apps, schema_editor):
    Source = apps.get_model("nutrients", "Source")
    NutrientForm = apps.get_model("nutrients", "NutrientForm")
    UpperLimit = apps.get_model("nutrients", "UpperLimit")

    UpperLimit.objects.filter(form__isnull=False).update(form=None)
    NutrientForm.objects.filter(code__in=[code for code, *_ in FORMS]).delete()
    Source.objects.filter(
        url__in=[url for _, _, url in SOURCES.values()],
        nutrientrequirement_rows__isnull=True,
        upperlimit_rows__isnull=True,
        energyrequirement_rows__isnull=True,
        intakerange_rows__isnull=True,
        nutrientform_rows__isnull=True,
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("nutrients", "0026_nutrient_forms"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]


