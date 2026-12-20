"""Find the stiffest MBB beam that fills half of its space, with GEMSEO, NeoFOAM and neofoam_fem.

Every cell has a density between empty and filled. GEMSEO's MMA changes all of them at once, from
the derivatives neofoam_fem computes. reference.py solves the same problem without any of them.

    pixi run tutorial tutorials/mbbBeam [--smoke]

writes ``history.csv``, ``optimum.json``, ``density.npy`` and the plots to
``results/tutorials/mbbBeam/``.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
from beam import CELLS_UP, FRACTION, Layout, discipline
from gemseo import create_scenario
from gemseo_neofoam import design_space
from plots import draw

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parents[1] / "results" / "tutorials" / HERE.name


def optimise(runs: Path, iterations: int) -> pd.DataFrame:
    """Lower the compliance from an even half density; a row per solve."""
    scenario = create_scenario(
        [discipline(runs)], "compliance", design_space(Layout), formulation_name="DisciplinaryOpt"
    )
    scenario.add_constraint("volume", constraint_type="ineq", value=FRACTION)
    scenario.execute(algo_name="MMA", max_iter=iterations, ineq_tolerance=1e-4)
    return history(runs)


def history(runs: Path) -> pd.DataFrame:
    """The outputs of every run folder, in the order they were solved."""
    folders = sorted(runs.iterdir(), key=lambda folder: (folder / "inputs.json").stat().st_mtime_ns)
    rows = [json.loads((folder / "outputs.json").read_text()) for folder in folders]
    return pd.DataFrame(rows).assign(run=[folder.name for folder in folders])


def best(table: pd.DataFrame) -> pd.Series:
    """The stiffest beam that is not over the allowed volume (but for the optimiser's tolerance)."""
    return table[table["volume"] <= FRACTION + 1e-4].sort_values("compliance").iloc[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--smoke", action="store_true", help="stop after three solves")
    arguments = parser.parse_args()
    shutil.rmtree(RESULTS, ignore_errors=True)
    RESULTS.mkdir(parents=True)

    table = optimise(RESULTS / "runs", 3 if arguments.smoke else 100)
    table.to_csv(RESULTS / "history.csv", index_label="solve")
    found = best(table)
    mesh = f"{3 * CELLS_UP}x{CELLS_UP}"
    reference = json.loads((HERE / "reference.json").read_text())[mesh]["compliance"]
    optimum = {
        "start": table["compliance"].iloc[0],
        "optimum": found["compliance"],
        "volume": found["volume"],
        "reference": reference,
        "solves": len(table),
    }
    (RESULTS / "optimum.json").write_text(json.dumps(optimum, indent=2) + "\n")
    np.save(
        RESULTS / "density.npy", np.load(RESULTS / f"runs/{found['run']}/case/constant/density.npy")
    )
    draw(RESULTS, table, RESULTS / "runs" / found["run"] / "case", reference)
    print(pd.Series(optimum).round(3).to_string())


if __name__ == "__main__":
    main()
