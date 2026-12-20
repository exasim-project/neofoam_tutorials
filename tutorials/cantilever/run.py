"""Find the stiffest 3D cantilever that fills a fifth of its space, with GEMSEO and neofoam_fem.

As tutorials/mbbBeam, in 3D: every solve runs on four MPI processes with an iterative solver.

    pixi run tutorial tutorials/cantilever [--cells-up 32] [--processes 4] [--smoke]

writes ``history.csv``, ``optimum.json`` and the plots to ``results/tutorials/cantilever/``.
reference_3d.py solves the coarse mesh, ``--cells-up 16``, without GEMSEO and NeoFOAM.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import pandas as pd
from cantilever import FRACTION, discipline, layout
from gemseo import create_scenario
from gemseo_neofoam import design_space
from plots import draw

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parents[1] / "results" / "tutorials" / HERE.name


def optimise(runs: Path, cells_up: int, processes: int, iterations: int) -> pd.DataFrame:
    """Lower the compliance from an even density; a row per solve."""
    inputs = layout(cells_up)
    scenario = create_scenario(
        [discipline(inputs, runs, cells_up, processes)],
        "compliance",
        design_space(inputs),
        formulation_name="DisciplinaryOpt",
    )
    scenario.add_constraint("volume", constraint_type="ineq", value=FRACTION)
    # MMA breaks a limit if that gains more than 1000 per unit: keep the objective small
    problem = scenario.formulation.optimization_problem
    problem.objective = problem.objective / 100
    scenario.execute(algo_name="MMA", max_iter=iterations, tol=1e-4, ineq_tolerance=1e-4)
    return history(runs)


def history(runs: Path) -> pd.DataFrame:
    """The outputs of every run folder, in the order they were solved."""
    folders = sorted(runs.iterdir(), key=lambda folder: (folder / "inputs.json").stat().st_mtime_ns)
    rows = [json.loads((folder / "outputs.json").read_text()) for folder in folders]
    return pd.DataFrame(rows).assign(run=[folder.name for folder in folders])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cells-up", type=int, default=32, help="cells over the height")
    parser.add_argument("--processes", type=int, default=4, help="MPI processes of a solve")
    parser.add_argument("--smoke", action="store_true", help="a coarse mesh and three solves")
    options = parser.parse_args()
    cells_up, solves = (8, 3) if options.smoke else (options.cells_up, 100)
    shutil.rmtree(RESULTS, ignore_errors=True)
    RESULTS.mkdir(parents=True)

    table = optimise(RESULTS / "runs", cells_up, options.processes, solves)
    table.to_csv(RESULTS / "history.csv", index_label="solve")
    allowed = table[table["volume"] <= FRACTION + 1e-4]
    best = allowed.loc[allowed["compliance"].idxmin()]
    references = json.loads((HERE / "reference.json").read_text())
    optimum = {
        "cells_up": cells_up,
        "start": table["compliance"].iloc[0],
        "optimum": best["compliance"],
        "volume": best["volume"],
        "reference": references.get(str(cells_up), {}).get("compliance"),
        "solves": len(table),
    }
    (RESULTS / "optimum.json").write_text(json.dumps(optimum, indent=2) + "\n")
    draw(RESULTS, table, RESULTS / "runs" / best["run"] / "case")
    print(pd.Series(optimum).to_string())


if __name__ == "__main__":
    main()
