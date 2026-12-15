import tempfile
from decimal import Decimal
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase
from django.utils import translation
from openpyxl import Workbook

from minersAll.foods.ciqual import CiqualValueError, parse_value
from minersAll.foods.management.commands.import_ciqual import NUTRIENT_COLUMNS
from minersAll.foods.models import Food, FoodGroup, FoodNutrient
from minersAll.nutrients.models import Nutrient

Qualifier = FoodNutrient.Qualifier

# Hand-written columns: they carry the tricky cases (line breaks inside headers,
# "< x", traces, missing values). The tests below are about these three.
CORE_HEADER = [
    "alim_grp_code", "alim_ssgrp_code", "alim_ssssgrp_code",
    "alim_grp_nom_eng", "alim_ssgrp_nom_eng", "alim_ssssgrp_nom_eng",
    "alim_code", "alim_nom_eng",
    "Calcium (mg\n100g)", "Iron (mg\n100g)", "Vitamin B1 or\nThiamin (mg\n100g)",
]

CORE_ROWS = [
    ["02", "0201", "020101", "fruits, vegetables,\nlegumes and nuts", "vegetables", "vegetables, raw",
     "20009", "Carrot,\nraw", "36,2", "< 0,25", "0,05"],
    ["02", "0204", "020405", "fruits, vegetables,\nlegumes and nuts", "fruits", "fruits from Martinique",
     "13401", "Mammee, raw", "-", "traces", "-"],
    ["00", "0000", "000000", None, None, None,
     "24999", "Dessert (average)", "67,6", "1,3", "0,045"],
]

CORE_CODES = {"calcium", "iron", "thiamin"}
CORE_VALUE_COUNT = 7

# Every other mapped column is generated from the command's own NUTRIENT_COLUMNS,
# so mapping a new nutrient needs no change here. The carrot gets a value for
# each of them; the mammee and the dessert get "-" (missing).
EXTRA_COLUMNS = [
    column for code, (column, _) in sorted(NUTRIENT_COLUMNS.items()) if code not in CORE_CODES
]

HEADER = CORE_HEADER + [column.replace(" 100g", "\n100g") for column in EXTRA_COLUMNS]

ROWS = [
    CORE_ROWS[0] + ["1,5"] * len(EXTRA_COLUMNS),
    CORE_ROWS[1] + ["-"] * len(EXTRA_COLUMNS),
    CORE_ROWS[2] + ["-"] * len(EXTRA_COLUMNS),
]


def write_workbook(folder, rows=ROWS, header=HEADER):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "food composition"
    sheet.append(header)
    for row in rows:
        sheet.append(row)
    path = Path(folder) / "ciqual.xlsx"
    workbook.save(path)
    return path


class ParseValueTests(SimpleTestCase):

    def test_comma_decimal_is_an_exact_value(self):
        self.assertEqual(parse_value("36,2"), (Decimal("36.2"), Qualifier.EXACT))

    def test_less_than_keeps_the_limit(self):
        self.assertEqual(parse_value("< 0,25"), (Decimal("0.25"), Qualifier.LESS_THAN))

    def test_less_than_split_over_two_lines(self):
        self.assertEqual(parse_value("<\n0,0001"), (Decimal("0.0001"), Qualifier.LESS_THAN))

    def test_traces_has_no_amount(self):
        self.assertEqual(parse_value("traces"), (None, Qualifier.TRACES))

    def test_dash_and_empty_cells_mean_no_value(self):
        for raw in ("-", "", None):
            with self.subTest(raw=raw):
                self.assertIsNone(parse_value(raw))

    def test_unknown_text_is_refused(self):
        with self.assertRaises(CiqualValueError):
            parse_value("about 3")

    def test_negative_and_non_finite_values_are_refused(self):
        for raw in ("-1", "NaN", "Infinity", "-Infinity"):
            with self.subTest(raw=raw):
                with self.assertRaises(CiqualValueError):
                    parse_value(raw)

    def test_traces_are_case_insensitive(self):
        self.assertEqual(parse_value("Traces"), (None, Qualifier.TRACES))


class LocalizedFoodNameTests(SimpleTestCase):

    def test_name_handles_deactivated_translations_and_french(self):
        food = Food(ciqual_code=1, name_en="Carrot", name_fr="Carotte")
        group = FoodGroup(code="02", name_en="Vegetables", name_fr="Légumes")
        with translation.override(None):
            self.assertEqual(food.name, "Carrot")
            self.assertEqual(group.name, "Vegetables")
        with translation.override("fr"):
            self.assertEqual(food.name, "Carotte")
            self.assertEqual(group.name, "Légumes")


class ImportCommandTests(TestCase):
    def run_import(self, **kwargs):
        with tempfile.TemporaryDirectory() as folder:
            path = write_workbook(folder, **kwargs)
            call_command("import_ciqual", str(path), stdout=StringIO())

    def test_foods_are_imported_with_clean_names(self):
        self.run_import()
        self.assertEqual(Food.objects.get(ciqual_code=20009).name_en, "Carrot, raw")

    def test_food_points_to_its_most_specific_group(self):
        self.run_import()
        carrot = Food.objects.get(ciqual_code=20009)
        self.assertEqual(carrot.group.code, "020101")
        self.assertEqual(carrot.group.parent.parent.code, "02")

    def test_food_without_a_group_is_kept(self):
        self.run_import()
        self.assertIsNone(Food.objects.get(ciqual_code=24999).group)

    def test_values_keep_their_qualifier(self):
        self.run_import()
        carrot_iron = FoodNutrient.objects.get(food__ciqual_code=20009, nutrient__code="iron")
        self.assertEqual(carrot_iron.amount_per_100g, Decimal("0.25"))
        self.assertEqual(carrot_iron.qualifier, Qualifier.LESS_THAN)

    def test_missing_values_create_no_rows(self):
        self.run_import()
        mammee = Food.objects.get(ciqual_code=13401)
        self.assertEqual(list(mammee.nutrients.values_list("nutrient__code", flat=True)), ["iron"])

    def test_running_twice_does_not_duplicate_anything(self):
        self.run_import()
        self.run_import()
        self.assertEqual(Food.objects.count(), 3)
        self.assertEqual(FoodGroup.objects.count(), 5)
        self.assertEqual(FoodNutrient.objects.count(), CORE_VALUE_COUNT + len(EXTRA_COLUMNS))

    def test_every_mapped_column_is_imported(self):
        self.run_import()
        carrot = Food.objects.get(ciqual_code=20009)
        self.assertEqual(
            set(carrot.nutrients.values_list("nutrient__code", flat=True)),
            set(NUTRIENT_COLUMNS),
        )

    def test_unexpected_unit_stops_the_import(self):
        Nutrient.objects.filter(code="calcium").update(unit=Nutrient.Unit.UG)
        with self.assertRaisesMessage(CommandError, "CIQUAL gives it in mg"):
            self.run_import()
        self.assertFalse(Food.objects.exists())

    def test_niacin_is_imported_although_ciqual_has_no_niacin_equivalents(self):
        self.run_import()
        niacin = FoodNutrient.objects.get(food__ciqual_code=20009, nutrient__code="niacin")
        self.assertEqual(niacin.nutrient.unit, Nutrient.Unit.MG_NE)
        self.assertEqual(niacin.amount_per_100g, Decimal("1.5"))

    def test_renamed_column_stops_the_import(self):
        header = [name.replace("Iron", "Fe") for name in HEADER]
        with self.assertRaisesMessage(CommandError, "Iron (mg 100g)"):
            self.run_import(header=header)
        self.assertFalse(Food.objects.exists())

    def test_protein_comes_from_the_crude_column_not_jones_factors(self):
        header = HEADER + ["Protein\n(g\n100g)", "Energy, N x\nJones'\nfactor, with\nfibres (kJ\n100g)"]
        rows = [row + ["9,9", "999"] for row in ROWS]
        self.run_import(header=header, rows=rows)
        carrot = Food.objects.get(ciqual_code=20009)
        for code in ("protein", "energy"):
            with self.subTest(code=code):
                value = carrot.nutrients.get(nutrient__code=code)
                self.assertEqual(value.amount_per_100g, Decimal("1.5"))

    def test_reimport_updates_existing_food_name(self):
        self.run_import()
        updated_rows = [list(row) for row in ROWS]
        updated_rows[0][7] = "Carrot, fresh, raw"
        self.run_import(rows=updated_rows)
        self.assertEqual(Food.objects.get(ciqual_code=20009).name_en, "Carrot, fresh, raw")

    def test_missing_or_corrupt_file_stops_with_command_error(self):
        with tempfile.TemporaryDirectory() as folder:
            missing = Path(folder) / "missing.xlsx"
            with self.assertRaises(CommandError):
                call_command("import_ciqual", str(missing), stdout=StringIO())

            corrupt = Path(folder) / "corrupt.xlsx"
            corrupt.write_text("not an excel file", encoding="utf-8")
            with self.assertRaises(CommandError):
                call_command("import_ciqual", str(corrupt), stdout=StringIO())

    def test_empty_sheet_or_invalid_code_stops_with_command_error(self):
        with tempfile.TemporaryDirectory() as folder:
            empty_path = write_workbook(folder, rows=[], header=[])
            with self.assertRaisesMessage(CommandError, "empty"):
                call_command("import_ciqual", str(empty_path), stdout=StringIO())

        bad_rows = [list(ROWS[0])]
        bad_rows[0][6] = "not-a-number"
        with self.assertRaises(CommandError):
            self.run_import(rows=bad_rows)

