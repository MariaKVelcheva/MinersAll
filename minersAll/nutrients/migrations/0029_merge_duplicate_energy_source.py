from django.db import migrations

# EFSA's 2013 energy opinion was saved twice: 0003 used its EFSA page and
# 0023 its DOI link, and get_or_create(url=...) can't tell those are the same
# paper. This keeps the first one (the 66 energy requirements point to it)
# and moves everything from the second onto it.
KEEP_URL = "https://www.efsa.europa.eu/en/efsajournal/pub/3005"
DUPLICATE = (
    "Scientific Opinion on Dietary Reference Values for energy",
    2013,
    "https://doi.org/10.2903/j.efsa.2013.3005",
)

# Every model with a foreign key to Source.
USES_SOURCE = [
    "NutrientRequirement",
    "UpperLimit",
    "IntakeRange",
    "NutrientForm",
    "EnergyRequirement",
    "EnergyIncrement",
]


def merge(apps, schema_editor):
    Source = apps.get_model("nutrients", "Source")
    duplicate = Source.objects.filter(url=DUPLICATE[2]).first()
    if duplicate is None:
        return  # nothing to merge
    keep = Source.objects.get(url=KEEP_URL)
    for name in USES_SOURCE:
        apps.get_model("nutrients", name).objects.filter(source=duplicate).update(source=keep)
    duplicate.delete()


def unmerge(apps, schema_editor):
    # Back to how 0023 left things: the energy increments on their own copy.
    Source = apps.get_model("nutrients", "Source")
    EnergyIncrement = apps.get_model("nutrients", "EnergyIncrement")
    title, year, url = DUPLICATE
    duplicate = Source.objects.create(title=title, year=year, url=url)
    EnergyIncrement.objects.filter(source__url=KEEP_URL).update(source=duplicate)


class Migration(migrations.Migration):

    dependencies = [
        ("nutrients", "0028_upper_limit_form_rule"),
    ]

    operations = [
        migrations.RunPython(merge, unmerge),
    ]

