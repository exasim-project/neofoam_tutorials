"""Initial residuals and clock times of a steady solver run, from its log.

Use it in a benchmark's ``metrics.py`` for a SIMPLE solver: NeoFOAM's and OpenFOAM's
logs print the same ``Solving for <field>, Initial residual = ...`` and ``ClockTime = ...``
lines, so the same table comes from a NeoFOAM run and an OpenFOAM reference run. An
iteration starts at the first field's solve; the ``ClockTime`` is in whole seconds.

Example::

    table = residuals(case / "log.solver", ["Ux", "Uy", "p", "k", "epsilon"])
    iterations = converged_at(table, {"Ux": 1e-3, "Uy": 1e-3, "p": 1e-2, "k": 1e-3})
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np
import pandas as pd

SOLVING = re.compile(r"Solving for (\w+), Initial residual = ([^,]+)")
CLOCK = re.compile(r"ClockTime = (\S+) s")


def residuals(log: Path, fields: Sequence[str]) -> pd.DataFrame:
    """One row per iteration: ``Time`` (1, 2, ...), ``<field>_res`` of ``fields``, ``clock_s``.

    Use :func:`converged_at` on it for the first iteration that meets a tolerance. Fields
    the log solves but ``fields`` leaves out (e.g. NeoN's empty direction ``Uz``) are
    dropped; an iteration starts at the solve of ``fields[0]``.

    Example::

        table = residuals(case / "log.solver", ["Ux", "Uy", "p"])
    """
    rows: list[dict[str, float]] = []
    for line in log.read_text().splitlines():
        solving = SOLVING.search(line)
        if solving:
            if solving.group(1) == fields[0]:
                rows.append({"Time": len(rows) + 1.0})
            if rows:
                rows[-1][f"{solving.group(1)}_res"] = float(solving.group(2))
        clock = CLOCK.search(line)
        if clock and rows:
            rows[-1]["clock_s"] = float(clock.group(1))
    table = pd.DataFrame(rows)
    return table[["Time", *(f"{field}_res" for field in fields), "clock_s"]]


def converged_at(table: pd.DataFrame, tolerance: Mapping[str, float]) -> float:
    """The first ``Time`` whose initial residuals all meet ``tolerance``, NaN if none does.

    Use it for the iteration a ``residualControl`` would have stopped at (NeoN's SIMPLE
    has none and runs to ``endTime``).

    Example::

        iterations = converged_at(table, {"Ux": 1e-3, "p": 1e-2})
    """
    met = np.all([table[f"{field}_res"] < tol for field, tol in tolerance.items()], axis=0)
    return float(table["Time"][met].iloc[0]) if met.any() else float("nan")
