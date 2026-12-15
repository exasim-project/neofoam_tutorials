"""The readable tables of each benchmark page: ``doc/_generated/<category>/<name>/*.rst``.

``conf.py`` calls :func:`render_all` (after ``sync_results.render_all``). Per benchmark:

* ``params.rst`` -- "Changed parameters" from ``benchmark.yaml``: one row per dimension
  (``Parameter | Meaning | Values | Smoke run``) and the case count. :data:`DIMENSIONS`
  says how to read a dimension's payloads, :data:`NOTES` adds a benchmark's remark;
* ``key_results.rst`` -- :func:`neofoam_tutorials.report.render_key_results`.

Only the benchmarks with a ``benchmark.yaml`` (singlePhase); :mod:`neofoam_tutorials.report`
renders those with a ``study.py``.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from neofoam_tutorials.report import KEY, render_key_results

ROOT = Path(__file__).resolve().parents[2]
BENCHMARKS = ROOT / "benchmarks"
GENERATED = ROOT / "doc" / "_generated"

Payloads = dict[str, Any]


def _cells(payload: Payloads) -> list[int]:
    """The block's cell counts, without the one-cell (empty) direction."""
    cells = payload["block_mesh_dict_config"]["blocks"][0]["cells"]
    return [c for c in cells if c != 1] or [1]


def _mesh(payload: Payloads) -> str:
    cells = _cells(payload)
    return str(cells[0]) if len(set(cells)) == 1 else " × ".join(map(str, cells))


def _mesh_meaning(variants: dict[str, Payloads]) -> str:
    square = all(len(set(_cells(p))) == 1 for p in variants.values())
    dim = len(_cells(next(iter(variants.values()))))
    if square:
        return f"cells per side n ({' × '.join(['n'] * dim)}; ``blockMeshDict`` blocks)"
    return "cells per direction (``blockMeshDict`` blocks)"


def _entry(key: str) -> Callable[[Payloads], str]:
    """A payload ``{key: value}``: show the value."""
    return lambda payload: str(payload[key])


_EXECUTORS = {"Serial": "Serial", "CPU": "CPU (OpenMP)", "GPU": "GPU (CUDA)"}

#: dimension -> (label, meaning, payload -> shown value); the meaning may be a function of
#: the dimension's variants
DIMENSIONS: dict[str, tuple[str, str | Callable[[dict[str, Payloads]], str], Any]] = {
    "mesh": ("Mesh", _mesh_meaning, _mesh),
    "neo_n_control_config": (
        "Executor",
        "NeoN backend (``controlDict`` ``executor``)",
        lambda p: _EXECUTORS.get(p["executor"], p["executor"]),
    ),
    "reconstruction_scheme_config": (
        "Method",
        "interface reconstruction (``fvSolution`` ``reconstructionScheme``)",
        _entry("reconstructionScheme"),
    ),
    "advection_scheme_config": (
        "Method",
        "interface advection (``fvSolution`` ``advectionScheme``)",
        _entry("advectionScheme"),
    ),
}

#: ``controlDict`` entries a ``control_dict_config`` variant may set: key -> (label, meaning)
CONTROL_DICT = {
    "maxAlphaCo": ("CFL (``maxAlphaCo``)", "interface Courant number; sets the fixed dt"),
    "deltaT": ("Time step (``deltaT``)", "fixed time step [s]"),
    "endTime": ("End time (``endTime``)", "simulated time [s]"),
    "adjustTimeStep": (
        "Time step (``adjustTimeStep``)",
        "fixed ``deltaT`` or adaptive (``maxCo``, ``maxAlphaCo``)",
    ),
}

#: benchmark -> dimension -> a remark appended to the meaning
NOTES: dict[str, dict[str, str]] = {
    "surfaceTension/staticDrop": {"mesh": "R/dx = n/4"},
    "advection/discUniFlow": {"mesh": "n80 … n320 commented out"},
    "singlePhase/pitzDaily": {
        "mesh": "shown: the first of five blocks; ``tutorial`` is OpenFOAM's mesh (12 225 "
        "cells), ``coarse`` halves every block (3 122 cells)"
    },
    "freeSurface/damBreak": {
        "mesh": "shown: the first of five blocks; ``x1`` is OpenFOAM's tutorial mesh (2 268 "
        "cells), ``x2`` doubles every block (9 072 cells)",
        "control_dict_config": "fixed: ``deltaT`` 1e-3; adaptive: ``maxCo`` = ``maxAlphaCo`` = 1",
    },
}


def _row(
    name: str, dimension: str, variants: dict[str, Payloads], smoke: list[str] | None
) -> list[str]:
    if dimension == "control_dict_config":
        keys = {k for p in variants.values() for k in p}
        key = keys.pop() if len(keys) == 1 else ""
        label, meaning = CONTROL_DICT.get(key, (f"``{dimension}``", ""))
        show: Callable[[Payloads], str] = (lambda p: str(p[key])) if key else str
    elif dimension in DIMENSIONS:
        label, meaning_of, show = DIMENSIONS[dimension]
        meaning = meaning_of(variants) if callable(meaning_of) else meaning_of
    else:
        label, meaning, show = f"``{dimension}``", "", None
    note = NOTES.get(name, {}).get(dimension)
    if note:
        meaning = f"{meaning}; {note}" if meaning else note

    def values(keep: list[str]) -> str:
        return ", ".join(show(variants[v]) if show else f"``{v}``" for v in keep)

    smoke_values = "all" if smoke is None or len(smoke) == len(variants) else values(smoke)
    return [label, meaning, values(list(variants)), smoke_values]


def _list_table(header: list[str], rows: list[list[str]], widths: str) -> list[str]:
    lines = [".. list-table::", "   :header-rows: 1", f"   :widths: {widths}", ""]
    for row in [header, *rows]:
        lines += [f"   * - {row[0]}", *(f"     - {cell}" for cell in row[1:])]
    return [*lines, ""]


def render_params(name: str) -> None:
    folder = BENCHMARKS / name
    spec = yaml.safe_load((folder / "benchmark.yaml").read_text())
    dims: dict[str, dict[str, Payloads]] = spec["dimensions"]
    smoke: dict[str, list[str]] = spec.get("smoke", {})
    rows = [_row(name, d, v, smoke.get(d)) for d, v in dims.items()]
    full = math.prod(len(v) for v in dims.values())
    reduced = math.prod(len(smoke.get(d, v)) for d, v in dims.items())
    counts = " × ".join(str(len(v)) for v in dims.values())
    lines = _list_table(["Parameter", "Meaning", "Values", "Smoke run"], rows, "16 40 30 14")
    lines += [
        f"**{full} cases** ({counts}); the smoke run (``--smoke``) has {reduced}. "
        f"The raw payloads are in ``benchmarks/{name}/benchmark.yaml``.",
        "",
    ]
    out = GENERATED / name
    out.mkdir(parents=True, exist_ok=True)
    (out / "params.rst").write_text("\n".join(lines))


def render_all() -> None:
    for path in sorted(BENCHMARKS.rglob("benchmark.yaml")):
        name = path.parent.relative_to(BENCHMARKS).as_posix()
        render_params(name)
        results = GENERATED / name / "results.csv"
        if name in KEY and results.exists():
            text = render_key_results(name, pd.read_csv(results))
            (GENERATED / name / "key_results.rst").write_text(text)


if __name__ == "__main__":
    render_all()
