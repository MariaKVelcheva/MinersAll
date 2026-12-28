from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from openpyxl import load_workbook

from minersAll.foods.ciqual import CiqualValueError, clean_text, is_empty_group, parse_value
from minersAll.foods.models import Food, FoodGroup, FoodNutrient
from minersAll.nutrients.models import Nutrient

SHEET = "food composition"

GROUP_LEVELS = (
    ("alim_grp_code", "alim_grp_nom_eng"),
    ("alim_ssgrp_code", "alim_ssgrp_nom_eng"),
    ("alim_ssssgrp_code", "alim_ssssgrp_nom_eng"),
)

NUTRIENT_COLUMNS = {
    "calcium": ("Calcium (mg 100g)", Nutrient.Unit.MG),
    "copper": ("Copper (mg 100g)", Nutrient.Unit.MG),
    "folate": (
        "Vitamin B9 or total folates, dietary folate equivalents, DFE (µg 100g)",
        Nutrient.Unit.UG_DFE,
    ),
    "iodine": ("Iodine (µg 100g)", Nutrient.Unit.UG),
    "iron": ("Iron (mg 100g)", Nutrient.Unit.MG),
    "magnesium": ("Magnesium (mg 100g)", Nutrient.Unit.MG),
    "manganese": ("Manganese (mg 100g)", Nutrient.Unit.MG),
    "niacin": ("Vitamin B3 or Niacin (mg 100g)", Nutrient.Unit.MG),
    "phosphorus": ("Phosphorus (mg 100g)", Nutrient.Unit.MG),
    "potassium": ("Potassium (mg 100g)", Nutrient.Unit.MG),
    "riboflavin": ("Vitamin B2 or Riboflavin (mg 100g)", Nutrient.Unit.MG),
    "selenium": ("Selenium (µg 100g)", Nutrient.Unit.UG),
    "sodium": ("Sodium (mg 100g)", Nutrient.Unit.MG),
    "thiamin": ("Vitamin B1 or Thiamin (mg 100g)", Nutrient.Unit.MG),
    "retinol": ("Retinol (µg 100g)", Nutrient.Unit.UG),
    "vitamin_a": ("Vitamin A activity, retinol equivalent (µg 100mg)", Nutrient.Unit.UG_RE),
    "vitamin_b12": ("Vitamin B12 (µg 100g)", Nutrient.Unit.UG),
    "vitamin_b6": ("Vitamin B6 (mg 100g)", Nutrient.Unit.MG),
    "vitamin_c": ("Vitamin C (mg 100g)", Nutrient.Unit.MG),
    "vitamin_e": ("Alpha-tocopherol (vitamine E)(mg 100g)", Nutrient.Unit.MG),
    "zinc": ("Zinc (mg 100g)", Nutrient.Unit.MG),
    "pantothenic_acid": ("Vitamin B5 or Pantothenic acid (mg 100g)", Nutrient.Unit.MG),
    "vitamin_k": ("Vitamin K1 (µg 100g)", Nutrient.Unit.UG),
    "vitamin_d": ("Vitamin D (µg 100g)", Nutrient.Unit.UG),
    # Energy as on EU food labels, in kJ (kcal is calculated, never imported).
    "energy": ("Energy, Regulation EU No 1169 2011 (kJ 100g)", Nutrient.Unit.KJ),
    # The crude column (N x 6.25), not "Protein (g 100g)", which uses Jones'
    # food-specific factors: EFSA's PRI defines protein as total N x 6.25.
    "protein": ("Protein, crude, N x 6.25 (g 100g)", Nutrient.Unit.G),
    "carbohydrate": ("Carbohydrate (g 100g)", Nutrient.Unit.G),
    "fat": ("Fat (g 100g)", Nutrient.Unit.G),
    "fibre": ("Fibres (g 100g)", Nutrient.Unit.G),
    "sugars": ("Sugars (g 100g)", Nutrient.Unit.G),
}

# Read only when the main column is empty for a food. CIQUAL 2025 has two vitamin E
# columns and never fills both: alpha-tocopherol (the form EFSA's target is about),
# or, for some foods, vitamin E of unspecified forms.
FALLBACK_COLUMNS = {
    "vitamin_e": "Vitamin E (mg 100g)",
}

# Unit differences accepted on purpose, as (CIQUAL unit, our unit). Every other
# difference stops the import.
# Niacin: CIQUAL gives niacin only (mg); our target is in niacin equivalents
# (mg NE = niacin + tryptophan / 60). CIQUAL has no tryptophan, so the imported
# values are a lower bound of the real NE.
ACCEPTED_UNIT_DIFFERENCES = {
    "niacin": (Nutrient.Unit.MG, Nutrient.Unit.MG_NE),
}


class Command(BaseCommand):
    help = "Import foods and their nutrient values from the CIQUAL Excel table (English version)."

    def add_arguments(self, parser):
        parser.add_argument("path", type=Path, help="Path to the CIQUAL .xlsx file")

    def handle(self, *args, path, **options):
        if not path.exists():
            raise CommandError(f"File not found: {path}")

        rows = self.read_rows(path)
        nutrients = self.matching_nutrients()

        with transaction.atomic():
            groups = self.import_groups(rows)
            foods = self.import_foods(rows, groups)
            values = self.import_values(rows, foods, nutrients)

        self.stdout.write(self.style.SUCCESS(
            f"Imported {len(groups)} groups, {len(foods)} foods and {values} nutrient values "
            f"for: {', '.join(sorted(nutrients))}."
        ))

    def read_rows(self, path):
        workbook = load_workbook(path, read_only=True)
        try:
            if SHEET not in workbook.sheetnames:
                raise CommandError(f"Sheet '{SHEET}' not found. Is this the CIQUAL table?")
            lines = list(workbook[SHEET].iter_rows(values_only=True))
        finally:
            workbook.close()

        header = [clean_text(cell) for cell in lines[0]]

        expected = {"alim_code", "alim_nom_eng"} | {code for code, _ in GROUP_LEVELS}
        expected |= {name for _, name in GROUP_LEVELS}
        expected |= {column for column, _ in NUTRIENT_COLUMNS.values()}
        expected |= set(FALLBACK_COLUMNS.values())
        missing = expected - set(header)
        if missing:
            raise CommandError(f"Columns not found in the file: {', '.join(sorted(missing))}")

        return [dict(zip(header, line)) for line in lines[1:]]

    def matching_nutrients(self):
        nutrients = {}
        for nutrient in Nutrient.objects.filter(code__in=NUTRIENT_COLUMNS):
            column, unit = NUTRIENT_COLUMNS[nutrient.code]
            accepted = ACCEPTED_UNIT_DIFFERENCES.get(nutrient.code) == (unit, nutrient.unit)
            if nutrient.unit != unit and not accepted:
                raise CommandError(
                    f"{nutrient} is stored in {nutrient.unit}, but CIQUAL gives it in {unit}."
                )
            nutrients[nutrient.code] = (nutrient, column)
        if not nutrients:
            raise CommandError("No matching nutrients in the database. Run the migrations first.")
        return nutrients

    def import_groups(self, rows):
        groups = {}
        for row in rows:
            parent = None
            for code_column, name_column in GROUP_LEVELS:
                code = clean_text(row[code_column])
                name = clean_text(row[name_column])
                if is_empty_group(code, name):
                    break
                if code not in groups:
                    groups[code], _ = FoodGroup.objects.update_or_create(
                        code=code,
                        defaults={"name_en": name, "parent": parent},
                    )
                parent = groups[code]
        return groups

    def import_foods(self, rows, groups):
        foods = {}
        for row in rows:
            code = int(clean_text(row["alim_code"]))
            foods[code], _ = Food.objects.update_or_create(
                ciqual_code=code,
                defaults={
                    "name_en": clean_text(row["alim_nom_eng"]),
                    "group": self.most_specific_group(row, groups),
                },
            )
        return foods

    def most_specific_group(self, row, groups):
        group = None
        for code_column, _ in GROUP_LEVELS:
            group = groups.get(clean_text(row[code_column]), group)
        return group

    def import_values(self, rows, foods, nutrients):
        FoodNutrient.objects.filter(
            food__in=foods.values(),
            nutrient__in=[nutrient for nutrient, _ in nutrients.values()],
        ).delete()

        values = []
        for row in rows:
            food = foods[int(clean_text(row["alim_code"]))]
            for nutrient, column in nutrients.values():
                fallback = FALLBACK_COLUMNS.get(nutrient.code)
                try:
                    parsed = parse_value(row[column])
                    if parsed is None and fallback:
                        parsed = parse_value(row[fallback])
                except CiqualValueError as error:
                    raise CommandError(f"Food {row['alim_code']}, {column}: {error}") from None
                if parsed is None:
                    continue
                amount, qualifier = parsed
                values.append(FoodNutrient(
                    food=food,
                    nutrient=nutrient,
                    amount_per_100g=amount,
                    qualifier=qualifier,
                ))

        FoodNutrient.objects.bulk_create(values, batch_size=1000)
        return len(values)

