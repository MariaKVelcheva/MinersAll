from __future__ import annotations

import logging
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING
from zipfile import BadZipFile

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from minersAll.foods.ciqual import CiqualValueError, clean_text, is_empty_group, parse_value
from minersAll.foods.models import Food, FoodGroup, FoodNutrient
from minersAll.nutrients.models import Nutrient

if TYPE_CHECKING:
    from collections.abc import Sequence

logger = logging.getLogger(__name__)

SHEET = "food composition"
BATCH_SIZE = 1000

GROUP_LEVELS: tuple[tuple[str, str], ...] = (
    ("alim_grp_code", "alim_grp_nom_eng"),
    ("alim_ssgrp_code", "alim_ssgrp_nom_eng"),
    ("alim_ssssgrp_code", "alim_ssssgrp_nom_eng"),
)

NUTRIENT_COLUMNS: dict[str, tuple[str, Nutrient.Unit]] = {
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
    "vitamin_e": ("Vitamin E (mg 100g)", Nutrient.Unit.MG),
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

# Unit differences accepted on purpose, as (CIQUAL unit, our unit). Every other
# difference stops the import.
# Niacin: CIQUAL gives niacin only (mg); our target is in niacin equivalents
# (mg NE = niacin + tryptophan / 60). CIQUAL has no tryptophan, so the imported
# values are a lower bound of the real NE.
ACCEPTED_UNIT_DIFFERENCES: dict[str, tuple[Nutrient.Unit, Nutrient.Unit]] = {
    "niacin": (Nutrient.Unit.MG, Nutrient.Unit.MG_NE),
}


@dataclass(frozen=True, slots=True)
class CiqualRow:
    """Validated food row keeping only the columns required for import."""

    ciqual_code: int
    name_en: str
    group_levels: tuple[tuple[str, str], ...]
    nutrient_cells: dict[str, object]


def _parse_alim_code(raw: object) -> int:
    text = clean_text(raw)
    try:
        code = int(text)
    except ValueError as exc:
        raise CommandError(f"Invalid CIQUAL food code: {raw!r}") from exc
    if code <= 0:
        raise CommandError(f"CIQUAL food code must be positive, got {code}.")
    return code


def _cell_at(row: Sequence[object], index: int) -> object:
    return row[index] if index < len(row) else None


class Command(BaseCommand):
    help = "Import foods and their nutrient values from the CIQUAL Excel table (English version)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("path", type=Path, help="Path to the CIQUAL .xlsx file")

    def handle(self, *args: object, path: Path, **options: object) -> None:
        if not path.is_file():
            raise CommandError(f"File not found: {path}")

        nutrients = self.matching_nutrients()
        rows = self.read_rows(path, nutrients)

        with transaction.atomic():
            groups = self.import_groups(rows)
            foods = self.import_foods(rows, groups)
            values = self.import_values(rows, foods, nutrients)

        logger.info(
            "CIQUAL import completed: %d groups, %d foods, %d nutrient values.",
            len(groups),
            len(foods),
            values,
        )
        self.stdout.write(self.style.SUCCESS(
            f"Imported {len(groups)} groups, {len(foods)} foods and {values} nutrient values "
            f"for: {', '.join(sorted(nutrients))}."
        ))

    def read_rows(
        self,
        path: Path,
        nutrients: dict[str, tuple[Nutrient, str]],
    ) -> list[CiqualRow]:
        try:
            workbook = load_workbook(path, read_only=True)
        except (InvalidFileException, BadZipFile, OSError) as exc:
            raise CommandError(f"Could not open Excel file '{path}': {exc}") from exc

        try:
            if SHEET not in workbook.sheetnames:
                raise CommandError(f"Sheet '{SHEET}' not found. Is this the CIQUAL table?")
            with closing(workbook[SHEET].iter_rows(values_only=True)) as rows_iter:
                header_row = next(rows_iter, None)
                if header_row is None or not any(clean_text(cell) for cell in header_row):
                    raise CommandError(f"Sheet '{SHEET}' is empty.")

                header = [clean_text(cell) for cell in header_row]
                expected = {"alim_code", "alim_nom_eng"} | {code for code, _ in GROUP_LEVELS}
                expected |= {name for _, name in GROUP_LEVELS}
                expected |= {column for column, _ in NUTRIENT_COLUMNS.values()}
                missing = expected - set(header)
                if missing:
                    raise CommandError(f"Columns not found in the file: {', '.join(sorted(missing))}")

                col_index = {name: idx for idx, name in enumerate(header)}
                code_idx = col_index["alim_code"]
                name_idx = col_index["alim_nom_eng"]
                group_indices = [(col_index[code_col], col_index[name_col]) for code_col, name_col in GROUP_LEVELS]
                nutrient_indices = {
                    code: col_index[column] for code, (_, column) in nutrients.items()
                }

                rows: list[CiqualRow] = []
                for raw_row in rows_iter:
                    if not any(clean_text(cell) for cell in raw_row):
                        continue
                    ciqual_code = _parse_alim_code(_cell_at(raw_row, code_idx))
                    name_en = clean_text(_cell_at(raw_row, name_idx))
                    if not name_en:
                        raise CommandError(f"Food {ciqual_code} is missing an English name.")
                    rows.append(CiqualRow(
                        ciqual_code=ciqual_code,
                        name_en=name_en,
                        group_levels=tuple(
                            (clean_text(_cell_at(raw_row, c_idx)), clean_text(_cell_at(raw_row, n_idx)))
                            for c_idx, n_idx in group_indices
                        ),
                        nutrient_cells={
                            code: _cell_at(raw_row, idx) for code, idx in nutrient_indices.items()
                        },
                    ))
                return rows
        finally:
            workbook.close()

    def matching_nutrients(self) -> dict[str, tuple[Nutrient, str]]:
        nutrients: dict[str, tuple[Nutrient, str]] = {}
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

    def import_groups(self, rows: Sequence[CiqualRow]) -> dict[str, FoodGroup]:
        groups: dict[str, FoodGroup] = {}
        for row in rows:
            parent: FoodGroup | None = None
            for code, name in row.group_levels:
                if is_empty_group(code, name):
                    break
                if code not in groups:
                    groups[code], _ = FoodGroup.objects.update_or_create(
                        code=code,
                        defaults={"name_en": name, "parent": parent},
                    )
                parent = groups[code]
        return groups

    def import_foods(
        self,
        rows: Sequence[CiqualRow],
        groups: dict[str, FoodGroup],
    ) -> dict[int, Food]:
        by_code: dict[int, Food] = {}
        for row in rows:
            by_code[row.ciqual_code] = Food(
                ciqual_code=row.ciqual_code,
                name_en=row.name_en,
                group=self.most_specific_group(row, groups),
            )
        if not by_code:
            return {}
        Food.objects.bulk_create(
            list(by_code.values()),
            batch_size=BATCH_SIZE,
            update_conflicts=True,
            unique_fields=["ciqual_code"],
            update_fields=["name_en", "group"],
        )
        return {
            food.ciqual_code: food
            for food in Food.objects.filter(ciqual_code__in=by_code.keys())
        }

    def most_specific_group(
        self,
        row: CiqualRow,
        groups: dict[str, FoodGroup],
    ) -> FoodGroup | None:
        group: FoodGroup | None = None
        for code, _ in row.group_levels:
            group = groups.get(code, group)
        return group

    def import_values(
        self,
        rows: Sequence[CiqualRow],
        foods: dict[int, Food],
        nutrients: dict[str, tuple[Nutrient, str]],
    ) -> int:
        if not foods:
            return 0
        FoodNutrient.objects.filter(
            food__in=foods.values(),
            nutrient__in=[nutrient for nutrient, _ in nutrients.values()],
        ).delete()

        # Deduplicate by (food_id, nutrient_id) in case a workbook repeats a CIQUAL code.
        by_key: dict[tuple[int, int], FoodNutrient] = {}
        for row in rows:
            food = foods[row.ciqual_code]
            for code, (nutrient, column) in nutrients.items():
                try:
                    parsed = parse_value(row.nutrient_cells[code])
                except CiqualValueError as error:
                    raise CommandError(f"Food {row.ciqual_code}, {column}: {error}") from error
                if parsed is None:
                    continue
                amount, qualifier = parsed
                by_key[(food.pk, nutrient.pk)] = FoodNutrient(
                    food=food,
                    nutrient=nutrient,
                    amount_per_100g=amount,
                    qualifier=qualifier,
                )

        values = list(by_key.values())
        FoodNutrient.objects.bulk_create(values, batch_size=BATCH_SIZE)
        return len(values)

