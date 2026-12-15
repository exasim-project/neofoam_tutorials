"""The rows a study runs, on the benchmarks' own ``runs.csv`` and ``smoke.csv``.

``--where`` replaces the sweep's ``--method``: it keeps the rows of one method. Every smoke
row must be a row of the full table, as the smoke run reuses the full run's cases.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from neofoam_tutorials.study import selected

BENCHMARKS = Path(__file__).resolve().parents[1] / "benchmarks"
STUDIES = sorted(p.parent for p in BENCHMARKS.rglob("study.py") if "results" not in p.parts)


def test_where_keeps_the_rows_of_one_method_and_executor() -> None:
    rows = selected(BENCHMARKS / "advection/discUniFlow/runs.csv", ["method=MULES", "executor=GPU"])

    assert [row["id"] for row in rows] == [
        "MULES_CFL01_n10_GPU",
        "MULES_CFL01_n20_GPU",
        "MULES_CFL01_n40_GPU",
        "MULES_CFL05_n10_GPU",
        "MULES_CFL05_n20_GPU",
        "MULES_CFL05_n40_GPU",
    ]


@pytest.mark.parametrize("folder", STUDIES, ids=lambda p: p.relative_to(BENCHMARKS).as_posix())
def test_smoke_rows_are_rows_of_the_full_table(folder: Path) -> None:
    smoke = selected(folder / "smoke.csv", [])

    assert smoke, f"{folder.name}: smoke.csv is empty"
    assert all(row in selected(folder / "runs.csv", []) for row in smoke), folder.name
