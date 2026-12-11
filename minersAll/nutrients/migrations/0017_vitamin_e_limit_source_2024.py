from django.db import migrations

# EFSA re-assessed the vitamin E UL in 2024 and kept the SCF values for every
# group (300 mg/day for adults, 260 mg/day for 15-17 years). The amounts seeded
# in 0014 are unchanged; only their source now points to the 2024 opinion.
NEW_SOURCE = (
    "Scientific opinion on the tolerable upper intake level for vitamin E",
    2024,
    "https://doi.org/10.2903/j.efsa.2024.8953",
)
OLD_SOURCE_URL = "https://www.efsa.europa.eu/sites/default/files/2024-05/ul-summary-report.pdf"


def use_2024_opinion(apps, schema_editor):
    Source = apps.get_model("nutrients", "Source")
    UpperLimit = apps.get_model("nutrients", "UpperLimit")

    title, year, url = NEW_SOURCE
    source, _ = Source.objects.get_or_create(url=url, defaults={"title": title, "year": year})
    UpperLimit.objects.filter(nutrient__code="vitamin_e").update(source=source)


def use_overview_again(apps, schema_editor):
    Source = apps.get_model("nutrients", "Source")
    UpperLimit = apps.get_model("nutrients", "UpperLimit")

    overview = Source.objects.get(url=OLD_SOURCE_URL)
    UpperLimit.objects.filter(nutrient__code="vitamin_e").update(source=overview)
    Source.objects.filter(url=NEW_SOURCE[2]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("nutrients", "0016_seed_folate"),
    ]

    operations = [
        migrations.RunPython(use_2024_opinion, use_overview_again),
    ]

