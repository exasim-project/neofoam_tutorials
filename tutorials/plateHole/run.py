"""Find the hole with the lowest stress in a pulled plate, with GEMSEO, NeoFOAM and neofoam_fem.

A thin plate is pulled along x twice as hard as along y. The hole must keep its area; its two
half axes are free. GEMSEO's SLSQP gets the derivatives of the stress from neofoam_fem's
automatic differentiation. Inglis' solution (exact.py) gives the answer for an infinite plate.

    pixi run tutorial tutorials/plateHole [--smoke]

writes ``history.csv``, ``optimum.json`` and the plots to ``results/tutorials/plateHole/``.
"""

from __future__ import annotations

import argparse
import json
import shutil
from math import pi
from pathlib import Path

import pandas as pd
import yaml
from exact import best_half_axes, peak_stress
from gemseo import create_scenario
from gemseo.disciplines.auto_py import AutoPyDiscipline
from gemseo_neofoam import design_space
from numpy import array
from plate import TEMPLATE, Hole, discipline
from plots import draw

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parents[1] / "results" / "tutorials" / HERE.name


# GEMSEO passes arrays to a function without type hints, as it does to the plate
def hole_area(width, height):  # type: ignore[no-untyped-def]
    area = pi * width * height
    return area


def hole_area_gradient(width, height):  # type: ignore[no-untyped-def]
    return pi * array([[height[0], width[0]]])


def optimise(runs: Path, iterations: int) -> pd.DataFrame:
    """Lower the peak stress from the circle of the template; every point GEMSEO tried."""
    area = AutoPyDiscipline(hole_area, py_jac=hole_area_gradient)
    scenario = create_scenario(
        [discipline(runs), area],
        "peak_stress",
        design_space(Hole),
        formulation_name="DisciplinaryOpt",
    )
    start = Hole()
    smallest = hole_area(start.width, start.height)
    scenario.add_constraint("area", constraint_type="ineq", value=smallest, positive=True)
    scenario.execute(algo_name="SLSQP", max_iter=iterations)
    points = scenario.to_dataset(opt_naming=False)
    columns = ("width", "height", "peak_stress")
    return pd.DataFrame(
        {name: points.get_view(variable_names=name).to_numpy().ravel() for name in columns}
    ).assign(best=lambda table: table.index == _best(scenario, table))


def _best(scenario: object, table: pd.DataFrame) -> int:
    found = scenario.optimization_result.x_opt  # type: ignore[attr-defined]
    return int(((table[["width", "height"]] - found) ** 2).sum(axis=1).idxmin())


def compared(history: pd.DataFrame) -> dict[str, dict[str, float]]:
    """The start, the optimum and the exact optimum of an infinite plate."""
    loads = yaml.safe_load((TEMPLATE / "constant/solid.yaml").read_text())["mechanical"]["patches"]
    pull_x, pull_y = loads["right"]["value"][0] / 1e6, loads["top"]["value"][1] / 1e6
    rows = {"start": history.iloc[0], "optimum": history[history["best"]].iloc[0]}
    table = {
        name: {column: float(row[column]) for column in ("width", "height", "peak_stress")}
        for name, row in rows.items()
    }
    width, height = best_half_axes(hole_area(Hole().width, Hole().height), pull_x, pull_y)
    lowest = peak_stress(width, height, pull_x, pull_y)
    return table | {"exact": {"width": width, "height": height, "peak_stress": lowest}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--smoke", action="store_true", help="stop after three points")
    arguments = parser.parse_args()
    shutil.rmtree(RESULTS, ignore_errors=True)
    RESULTS.mkdir(parents=True)

    history = optimise(RESULTS / "runs", 3 if arguments.smoke else 30)
    history.to_csv(RESULTS / "history.csv", index_label="point")
    table = compared(history)
    (RESULTS / "optimum.json").write_text(json.dumps(table, indent=2) + "\n")
    draw(RESULTS, history, table)
    print(pd.DataFrame(table).T.round(2).to_string())


if __name__ == "__main__":
    main()
