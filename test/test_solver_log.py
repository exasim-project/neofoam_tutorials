"""The residual table and the convergence iteration of a solver log (``solver_log``).

The log is written the way NeoFOAM and OpenFOAM print it, with a field the table leaves
out (``Uz``, NeoN's empty direction) between the ones it keeps.
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from neofoam_tutorials.solver_log import converged_at, residuals

FIELDS = ["Ux", "Uy", "p"]


def _write_log(path: Path) -> Path:
    lines = []
    for iteration, scale in enumerate((1.0, 1e-3, 1e-5), start=1):
        for field in ("Ux", "Uy", "Uz", "p"):
            residual = 10 * scale if field == "p" else scale
            lines.append(f"GAMG:  Solving for {field}, Initial residual = {residual}, x")
        lines.append(f"ExecutionTime = 0.5 s  ClockTime = {2 * iteration} s")
    path.write_text("\n".join(lines) + "\n")
    return path


def test_residuals_are_one_row_per_iteration(tmp_path: Path) -> None:
    table = residuals(_write_log(tmp_path / "log.solver"), FIELDS)

    assert list(table.columns) == ["Time", "Ux_res", "Uy_res", "p_res", "clock_s"]
    assert list(table["Time"]) == [1, 2, 3]
    assert list(table["clock_s"]) == [2, 4, 6]
    assert table["p_res"].iloc[1] == pytest.approx(1e-2)


@pytest.mark.parametrize(
    ("tolerance", "expected"),
    [({"Ux": 1e-2, "p": 1e-1}, 2.0), ({"Ux": 1e-4, "p": 1e-3}, 3.0), ({"Ux": 1e-6}, None)],
)
def test_converged_at_is_the_first_iteration_meeting_the_tolerance(
    tmp_path: Path, tolerance: dict[str, float], expected: float | None
) -> None:
    table = residuals(_write_log(tmp_path / "log.solver"), FIELDS)

    iteration = converged_at(table, tolerance)

    assert iteration == expected if expected is not None else math.isnan(iteration)
