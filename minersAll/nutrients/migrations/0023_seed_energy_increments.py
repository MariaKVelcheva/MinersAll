from decimal import Decimal

from django.db import migrations

SOURCE = (
    "Scientific Opinion on Dietary Reference Values for energy",
    2013,
    "https://doi.org/10.2903/j.efsa.2013.3005",
)

# EFSA's extra energy needs (500 kcal/day = 2.1 MJ/day).
# Pregnancy: EFSA gives 70, 260 and 500 kcal/day for the three trimesters. The
# app does not know the trimester, so it uses the third-trimester value: for a
# target, slightly too high is safer than too low.
# Lactation: EFSA's value is for exclusive breastfeeding in the first six
# months; mixed feeding needs less.
INCREMENTS = [
    ("pregnant", "2.1", "Third trimester (EFSA: +0.29, +1.1 and +2.1 MJ/day by trimester)"),
    ("breastfeeding", "2.1", "Exclusive breastfeeding, first six months after birth"),
]


def seed(apps, schema_editor):
    Source = apps.get_model("nutrients", "Source")
    EnergyIncrement = apps.get_model("nutrients", "EnergyIncrement")
    Condition = apps.get_model("accounts", "Condition")

    title, year, url = SOURCE
    source, _ = Source.objects.get_or_create(url=url, defaults={"title": title, "year": year})

    for code, mj_per_day, note in INCREMENTS:
        EnergyIncrement.objects.update_or_create(
            condition=Condition.objects.get(code=code),
            defaults={"mj_per_day": Decimal(mj_per_day), "note": note, "source": source},
        )


def unseed(apps, schema_editor):
    Source = apps.get_model("nutrients", "Source")
    EnergyIncrement = apps.get_model("nutrients", "EnergyIncrement")

    EnergyIncrement.objects.all().delete()
    Source.objects.filter(url=SOURCE[2]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("nutrients", "0022_energyincrement"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]

