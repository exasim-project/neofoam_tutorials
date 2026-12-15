"""The discUniFlow benchmark's smoke runs (``smoke.csv``), as ``study.py --smoke`` reads them."""

from __future__ import annotations

import csv
from pathlib import Path

PAPER = Path(__file__).resolve().parent


def _rows(table: str) -> list[dict[str, str]]:
    with (PAPER / table).open(newline="") as file:
        return list(csv.DictReader(file))


def test_smoke_run_sweeps_the_coarsest_mesh_one_cfl_serial_and_both_methods() -> None:
    smoke = _rows("smoke.csv")

    assert {row["mesh"] for row in smoke} == {"n10"}
    assert {row["maxAlphaCo"] for row in smoke} == {"0.1"}
    assert {row["executor"] for row in smoke} == {"Serial"}
    assert [row["method"] for row in smoke] == ["isoAdvector", "MULES"]
    assert all(row in _rows("runs.csv") for row in smoke)
