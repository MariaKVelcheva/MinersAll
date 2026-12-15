from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Literal, Protocol

if TYPE_CHECKING:
    from collections.abc import Sequence

SYMBOLS: list[str] = (
    "H He "
    "Li Be B C N O F Ne "
    "Na Mg Al Si P S Cl Ar "
    "K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr "
    "Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe"
).split()

PERIOD_STARTS: dict[int, int] = {1: 1, 2: 3, 3: 11, 4: 19, 5: 37, 6: 55}

CellKind = Literal["tile", "ghost", "blank", "gap"]


class AtomicNutrient(Protocol):
    @property
    def atomic_number(self) -> int | None: ...


class AtomicTotal(Protocol):
    @property
    def nutrient(self) -> AtomicNutrient: ...


def position(atomic_number: int) -> tuple[int, int]:
    if not 1 <= atomic_number < PERIOD_STARTS[6]:
        raise ValueError(f"No layout for atomic number {atomic_number}.")
    period = max(p for p, start in PERIOD_STARTS.items() if start <= atomic_number)
    offset = atomic_number - PERIOD_STARTS[period]
    if period == 1:
        return period, 1 if offset == 0 else 18
    if period in (2, 3):
        # Groups 1-2, then a jump over the d-block to groups 13-18.
        return period, offset + 1 if offset < 2 else offset + 11
    return period, offset + 1


_POSITION_TO_ATOMIC: dict[tuple[int, int], int] = {
    position(atomic_number): atomic_number for atomic_number in range(1, PERIOD_STARTS[6])
}


def element_at(period: int, group: int) -> int | None:
    return _POSITION_TO_ATOMIC.get((period, group))


@dataclass
class Cell:
    kind: CellKind
    total: AtomicTotal | None = None
    symbol: str = ""
    number: int | None = None


@dataclass
class Row:
    period: int
    cells: list[Cell] = field(default_factory=list)


@dataclass
class PeriodicTable:
    columns: list[int | None]
    rows: list[Row]

    @property
    def headers(self) -> list[str | int]:
        return ["⋯" if group is None else group for group in self.columns]

    @property
    def grid_columns(self) -> str:
        """CSS grid-template-columns: a period label, then a track per column."""
        tracks = ["var(--gap-col)" if group is None else "var(--tile-size)" for group in self.columns]
        return " ".join(["var(--period-col)", *tracks])


def periodic_table(totals: Sequence[AtomicTotal]) -> PeriodicTable:
    """Build the layout from the mineral totals (each has nutrient.atomic_number)."""
    tracked: dict[int, AtomicTotal] = {}
    for total in totals:
        atomic_number = total.nutrient.atomic_number
        if atomic_number is not None:
            tracked[atomic_number] = total
    if not tracked:
        return PeriodicTable(columns=[], rows=[])

    positions = {number: position(number) for number in tracked}
    groups = sorted({group for _, group in positions.values()})
    periods = sorted({period for period, _ in positions.values()})

    columns: list[int | None] = []
    for group in groups:
        if columns and columns[-1] is not None and group != columns[-1] + 1:
            columns.append(None)
        columns.append(group)

    rows: list[Row] = []
    for period in range(periods[0], periods[-1] + 1):
        row = Row(period=period)
        for group in columns:
            if group is None:
                row.cells.append(Cell("gap"))
                continue
            number = element_at(period, group)
            if number is None:
                row.cells.append(Cell("blank"))
            elif number in tracked:
                row.cells.append(Cell("tile", total=tracked[number]))
            else:
                row.cells.append(Cell("ghost", symbol=SYMBOLS[number - 1], number=number))
        rows.append(row)
    return PeriodicTable(columns=columns, rows=rows)

