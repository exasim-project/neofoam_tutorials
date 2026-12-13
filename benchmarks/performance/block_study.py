# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 NeoFOAM authors

"""The study that ``equations``, ``fieldOperations`` and ``linearSolvers`` share.

1. ``mesh.csv``: mesh the unit box of ``operators/mesh``, n^3 cells.
2. A row of the topic's ``runs.csv``: a test program times its blocks, started ``STARTS`` times.
3. ``blocks.csv``: the median of the starts, and how far the results are from OpenFOAM's.
"""

import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from neofoam.tooling.casebuild import configs, from_template, param, patch, run, take
from neofoam.tooling.study import Runs, Study
from neofoam.tools.block_mesh import BlockMeshDictConfig

#: a program that happens to run slowly as a whole is not visible in its own calls
STARTS = 3
LAST_START = f"start{STARTS}"
MESH = "constant/polyMesh/"
CELLS = {BlockMeshDictConfig: {"blocks": [{"cells": [param("n"), param("n"), param("n")]}]}}
SOURCE = "{study_dir}/../../../src"
# as in operators/study.py: all threads for NeoN, OpenFOAM's temporaries stay in the process
ENVIRONMENT = (
    "env",
    "--unset=OMP_NUM_THREADS",
    f"PYTHONPATH={SOURCE}",  # the package need not be installed
    "GLIBC_TUNABLES=glibc.malloc.mmap_threshold=4294967296:glibc.malloc.trim_threshold=8589934592",
)


def block_study(test_program: str, compare: Callable[..., None], base_dir: Path) -> Study:
    """The study of one topic: *test_program* on every row of the topic's ``runs.csv``."""
    meshes = (
        from_template("../operators/mesh") | configs(CELLS) | run("blockMesh", outputs=[MESH])
    ).over("../mesh.csv")
    blocks = (
        from_template("../case")
        | take(MESH, by="mesh")
        | patch("system/controlDict", {"executor": param("backend")})
    )
    program = f"{SOURCE}/neofoam_tutorials/solvers/{test_program}"
    for start in range(1, STARTS + 1):
        folder = f"start{start}/"
        values = ["values"] if start == 1 else []  # large: one start is enough to compare
        blocks = blocks | run(*ENVIRONMENT, "python", program, folder, *values, outputs=[folder])
    return Study(meshes >> blocks.over("runs.csv") >> compare, base_dir=base_dir)


def run_again(study: Study) -> None:
    """Run *study* in ``results/work`` and time every block again; only the meshes are kept.

    Snakemake compares the files of the study: it would keep the old times, also after a rebuild
    of NeoN.
    """
    work = study.base_dir / "results" / "work"
    shutil.rmtree(work / "runs" / "runs", ignore_errors=True)
    (work / "blocks.csv").unlink(missing_ok=True)
    # one run at a time: parallel runs would share the cores and the GPU being timed
    study.run(work, jobs=1)


def gather(runs: Runs, table: Path) -> None:
    """Write the blocks of all *runs* to *table*, with the difference from OpenFOAM's result."""
    paths = {(each["mesh"], each["backend"]): Path(each["path"]) for each in runs}
    frames = []
    for (mesh, backend), path in paths.items():
        starts = pd.concat(pd.read_csv(file) for file in path.glob("start*/blocks.csv"))
        frame = starts.groupby("block", sort=False, as_index=False).median()
        reference = paths[(mesh, "pybFoam")]
        frame["difference"] = [
            _difference(reference / "start1" / f"{name}.npz", path / "start1" / f"{name}.npz")
            for name in frame["block"]
        ]
        frames.append(frame.assign(mesh=mesh, backend=backend))
    pd.concat(frames).to_csv(table, index=False)


def _difference(reference: Path, values: Path) -> float:
    """The largest difference over the largest reference value, of all arrays in the files."""
    expected, actual = np.load(reference), np.load(values)
    return max(_relative(expected[name], actual[name]) for name in expected.files)


def _relative(expected: Any, actual: Any) -> float:
    return float(np.abs(actual - expected).max() / np.abs(expected).max())
