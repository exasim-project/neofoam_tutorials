"""The benchmark pages' snapshot ``doc/_generated/<category>/<name>/`` and its include files.

``benchmarks/report.py`` replaces a benchmark's snapshot by its run (:func:`write_snapshot`:
``results.csv``, ``changes.json`` against the previous snapshot, the charts), then renders
the include files of every page (:func:`render_all`, also called by ``doc/conf.py``, so a
plain ``sphinx-build`` builds the committed snapshot without NeoFOAM):

* ``params.rst`` -- the columns of ``runs.csv``, their values and those of ``smoke.csv``;
* ``key_results.rst`` -- the :data:`KEY` columns of ``results.csv`` for the base executor,
  the wall time per executor and the executors' largest relative difference;
* ``changes.rst`` -- the drastic changes against the previous snapshot;
* ``plots.rst`` -- one figure per chart.
"""

from __future__ import annotations

import json
import math
import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path

import pandas as pd

from .suite.changes import FACTOR, FLAGGED, compare

ROOT = Path(__file__).resolve().parents[2]
BENCHMARKS = ROOT / "benchmarks"
SNAPSHOTS = ROOT / "doc" / "_generated"
MAX_WIDTH = 900

#: benchmark -> the results.csv columns of its key-results table
KEY = {
    "reconstruction/circle": ["LNormalInf", "LNormal1", "LCentreInf", "LCentre1"],
    "advection/discUniFlow": ["Eshape", "Emass", "Ebound", "steps"],
    "advection/discUniFlowTestsuite": ["Eshape", "Emass", "Ebound", "steps"],
    "surfaceTension/staticDrop": ["dp", "sigma_R", "dp_err", "maxU_max", "Ca_max"],
    "acceleration/tiltedBox": ["maxU_10ms", "maxU_max", "p_err_max", "p_err_mean"],
    "freeSurface/damBreak": ["steps", "T_Z189", "water_change"],
    "singlePhase/cavity": ["u_L2", "u_Linf", "v_L2", "v_Linf", "dU", "steps"],
    "singlePhase/pitzDaily": ["nCells", "x_r_h", "Umin_xh1", "Umin_xh3", "Umin_xh5"],
}

#: results.csv column -> readable header
HEADERS = {
    "mesh": "Mesh",
    "method": "Method",
    "time_step": "Time step",
    "CFL": "CFL",
    "LNormalInf": "normal L∞",
    "LNormal1": "normal L1",
    "LCentreInf": "centre L∞",
    "LCentre1": "centre L1",
    "Eshape": "E1 (shape)",
    "Emass": "mass error",
    "Ebound": "bound error",
    "steps": "steps",
    "dp": "Δp [Pa]",
    "sigma_R": "σ/R [Pa]",
    "dp_err": "\\|Δp R/σ − 1\\|",
    "maxU_max": "max\\|U\\| over t [m/s]",
    "Ca_max": "Ca max",
    "maxU_10ms": "max\\|U\\| at 0.01 s [m/s]",
    "p_err_max": "p error max",
    "p_err_mean": "p error mean",
    "T_Z189": "T at Z = 1.89",
    "water_change": "water volume change",
    "u_L2": "u error L2 [m/s]",
    "u_Linf": "u error L∞ [m/s]",
    "v_L2": "v error L2 [m/s]",
    "v_Linf": "v error L∞ [m/s]",
    "dU": "\\|ΔU\\| last 2 s [m/s]",
    "nCells": "cells",
    "x_r_h": "x_r / h",
    "Umin_xh1": "min Ux/U, x/h = 1",
    "Umin_xh3": "x/h = 3",
    "Umin_xh5": "x/h = 5",
}

#: runs.csv column -> (parameter, meaning)
PARAMETERS = {
    "mesh": ("Mesh", "a row of ``mesh.csv``: the cells of the ``blockMeshDict`` blocks"),
    "executor": ("Executor", "NeoN backend (``controlDict`` ``executor``)"),
    "maxAlphaCo": ("CFL (``maxAlphaCo``)", "interface Courant number; sets the fixed dt"),
    "method": ("Method", "the interface scheme (``fvSolution``)"),
    "adjustTimeStep": (
        "Time step (``adjustTimeStep``)",
        "fixed ``deltaT`` or adaptive (``maxCo``, ``maxAlphaCo``)",
    ),
}

#: benchmark -> runs.csv column -> a remark appended to the meaning
NOTES: dict[str, dict[str, str]] = {
    "surfaceTension/staticDrop": {"mesh": "R/dx = n/4"},
    "singlePhase/pitzDaily": {
        "mesh": "``tutorial`` is OpenFOAM's mesh (12 225 cells), ``coarse`` halves every "
        "block (3 122 cells)"
    },
    "freeSurface/damBreak": {
        "mesh": "``x1`` is OpenFOAM's tutorial mesh (2 268 cells), ``x2`` doubles every "
        "block (9 072 cells)",
        "adjustTimeStep": "no: ``deltaT`` 1e-3; yes: ``maxCo`` = ``maxAlphaCo`` = 1",
    },
}

EXECUTOR, BASE, WALL = "executor", "Serial", "wall_s"
#: the executor agreement leaves out round-off-level values below this
FLOOR = 1e-10

Charts = Callable[[Path, dict[str, pd.DataFrame], Path], None]


def names() -> list[str]:
    """``<category>/<name>`` of every benchmark (a folder with a ``runs.csv``)."""
    tables = (p for p in BENCHMARKS.rglob("runs.csv") if "results" not in p.parts)
    return sorted(p.parent.relative_to(BENCHMARKS).as_posix() for p in tables)


def labels(results: pd.DataFrame) -> list[str]:
    """The columns that name a case's variant: those between ``case`` and ``Time``."""
    return list(results.columns[1 : results.columns.get_loc("Time")])


def references(name: str) -> dict[str, pd.DataFrame]:
    """The benchmark's stored tables, ``reference/*.csv`` by file stem."""
    folder = BENCHMARKS / name / "reference"
    return {p.stem: pd.read_csv(p) for p in sorted(folder.glob("*.csv"))}


def write_snapshot(name: str, charts: Charts) -> None:
    """Replace the snapshot of *name* by its run in ``results/work``, with *charts* drawn.

    ``changes.json`` holds the run's drastic changes against the replaced snapshot.
    Example::

        write_snapshot("acceleration/tiltedBox", study.charts)
    """
    from PIL import Image

    work, snapshot = BENCHMARKS / name / "results" / "work", SNAPSHOTS / name
    results = pd.read_csv(work / "results.csv")
    old = snapshot / "results.csv"
    found = compare(
        results, pd.read_csv(old) if old.exists() else results.iloc[0:0], labels(results)
    )
    shutil.rmtree(snapshot, ignore_errors=True)
    (snapshot / "plots").mkdir(parents=True)
    shutil.copy2(work / "results.csv", snapshot / "results.csv")
    (snapshot / "changes.json").write_text(json.dumps({"changes": found}, indent=2) + "\n")
    with tempfile.TemporaryDirectory() as drawn:
        charts(work, references(name), Path(drawn))
        for png in sorted(Path(drawn).glob("*.png")):
            with Image.open(png) as drawn_image:
                image = drawn_image.convert("RGB")
                if image.width > MAX_WIDTH:
                    height = round(image.height * MAX_WIDTH / image.width)
                    image = image.resize((MAX_WIDTH, height), Image.Resampling.LANCZOS)
                image.quantize(colors=256).save(snapshot / "plots" / png.name, optimize=True)


def _cell(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        return "" if math.isnan(value) else f"{value:.4g}"
    return str(value)


def _list_table(header: list[str], rows: list[list[str]], widths: str = "auto") -> list[str]:
    lines = [".. list-table::", "   :header-rows: 1", f"   :widths: {widths}", ""]
    for row in [header, *rows]:
        lines += [f"   * - {row[0]}", *(f"     - {cell}" for cell in row[1:])]
    return [*lines, ""]


def render_params(name: str) -> str:
    """The columns of ``runs.csv``: what each sets, its values and those of the smoke run."""
    folder = BENCHMARKS / name
    runs = pd.read_csv(folder / "runs.csv", dtype=str)
    smoke = pd.read_csv(folder / "smoke.csv", dtype=str)
    rows = []
    for column in runs.columns[1:]:
        label, meaning = PARAMETERS.get(column, (f"``{column}``", ""))
        note = NOTES.get(name, {}).get(column)
        meaning = f"{meaning}; {note}" if note else meaning
        values = list(dict.fromkeys(runs[column]))
        kept = list(dict.fromkeys(smoke[column]))
        rows.append(
            [label, meaning, ", ".join(values), "all" if kept == values else ", ".join(kept)]
        )
    lines = _list_table(["Parameter", "Meaning", "Values", "Smoke run"], rows, "16 40 30 14")
    lines += [
        f"**{len(runs)} cases**, the rows of ``benchmarks/{name}/runs.csv``; the smoke run "
        f"(``--smoke``, ``smoke.csv``) has {len(smoke)}.",
        "",
    ]
    return "\n".join(lines)


def _executors(results: pd.DataFrame) -> list[str]:
    if EXECUTOR not in results:
        return []
    return [BASE, *(e for e in dict.fromkeys(results[EXECUTOR]) if e != BASE)]


def _agreement(results: pd.DataFrame, base: pd.DataFrame, groups: list[str], key: list[str]) -> str:
    """How far the other executors are from the base one in the *key* columns."""
    merged = results.merge(base[[*groups, *key]], on=groups, suffixes=("", "_base"))
    diff = 0.0
    for c in key:
        ref = merged[f"{c}_base"].abs()
        rel = (merged[c] - merged[f"{c}_base"]).abs()[ref > FLOOR] / ref[ref > FLOOR]
        diff = max(diff, float(rel.max()) if len(rel) else 0.0)
    if diff == 0:
        return "are bitwise identical to it in these columns"
    return (
        f"agree with it to {diff:.1g} (relative, in these columns; round-off "
        f"values below {FLOOR:g} left out)"
    )


def render_key_results(name: str, results: pd.DataFrame) -> str:
    """The :data:`KEY` columns for the base executor, the wall times of every executor."""
    key = KEY[name]
    groups = [c for c in labels(results) if c != EXECUTOR]
    shown = [c for c in groups if results[c].nunique() > 1]
    executors = _executors(results)
    base = results[results[EXECUTOR] == BASE] if executors else results
    order = {v: i for c in groups for i, v in enumerate(dict.fromkeys(results[c]))}
    base = base.sort_values(groups, key=lambda col: col.map(order))
    walls = bool(executors) and WALL in results
    header = [HEADERS.get(c, c) for c in [*shown, *key]]
    if walls:
        header.append(f"wall [s] {' / '.join(executors)}")
    rows = []
    for _, row in base.iterrows():
        cells = [_cell(row[c]) for c in [*shown, *key]]
        if walls:
            wall = results[(results[groups] == row[groups]).all(axis=1)].set_index(EXECUTOR)[WALL]
            cells.append(" / ".join(f"{wall[e]:.2g}" for e in executors))
        rows.append(cells)
    lines = _list_table(header, rows)
    if len(executors) > 1:
        others = " and ".join(e for e in executors if e != BASE)
        lines += [
            f"Rows: the {BASE} executor. {others} {_agreement(results, base, groups, key)}.",
            "",
        ]
    lines += [
        f"All {len(results)} cases and columns: "
        f":download:`results.csv </_generated/{name}/results.csv>`, changes against the "
        f"previous snapshot: :download:`changes.json </_generated/{name}/changes.json>`.",
        "",
    ]
    return "\n".join(lines)


def render_changes(snapshot: Path) -> str:
    """The flagged changes and the new cases of ``changes.json``."""
    changes = json.loads((snapshot / "changes.json").read_text())["changes"]
    flagged = sum(c["kind"] in FLAGGED for c in changes)
    lines = [
        f"Against the previous snapshot: {flagged} flagged (a metric off by more than a "
        f"factor {FACTOR:g}, a case missing or NaN), "
        f"{len(changes) - flagged} new cases.",
        "",
    ]
    if changes:
        rows = [
            [c["case"], c["column"], f"**{c['kind']}**", _cell(c["old"]), _cell(c["new"])]
            for c in changes
        ]
        lines += _list_table(["case", "column", "change", "snapshot", "run"], rows)
    return "\n".join(lines)


def render_plots(name: str) -> str:
    """One figure per chart of the snapshot."""
    lines = []
    for png in sorted((SNAPSHOTS / name / "plots").glob("*.png")):
        lines += [f".. figure:: /_generated/{name}/plots/{png.name}", f"   :alt: {png.stem}", ""]
        lines += [f"   ``{png.stem}``", ""]
    return "\n".join(lines)


def render_all() -> None:
    """Write the include files of every benchmark page from the committed snapshot."""
    for name in names():
        snapshot = SNAPSHOTS / name
        snapshot.mkdir(parents=True, exist_ok=True)
        (snapshot / "params.rst").write_text(render_params(name))
        if not (snapshot / "results.csv").exists():
            continue
        results = pd.read_csv(snapshot / "results.csv")
        (snapshot / "key_results.rst").write_text(render_key_results(name, results))
        (snapshot / "changes.rst").write_text(render_changes(snapshot))
        (snapshot / "plots.rst").write_text(render_plots(name))
