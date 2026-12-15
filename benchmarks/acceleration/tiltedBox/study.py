"""Tilted box: hydrostatic balance and the spurious currents of the gravity force.

TwoPhaseFlow's run/benchmark/acceleration/tiltedBox (numufoam's acceleration/tiltedBox with
rho 1000/1): the unit box tilted by 30 degrees (rotated blockMesh vertices), water below the
flat interface z = 0.1345, g = (0 0 -9.81), sigma 0, adaptive time step (Co 0.2) to t = 0.1.
The fluids should stay at rest; the face force ghf snGrad(rho) across the interface drives a
spurious current instead. NeoFOAM's incompressibleVoFNeoN on every mesh of mesh.csv (another
tilt angle is a case with rotated vertices) and executor of runs.csv; TwoPhaseFlow's maxU at
t = 0.01 (reference/twophaseflow.csv) is the reference.
"""

from pathlib import Path
from typing import Annotated

import numpy as np
import pandas as pd
from neofoam.tooling.casebuild import param
from neofoam.tooling.study import Out, Runs, Study

from neofoam_tutorials.study import gather, main, merged, meshes, solve
from neofoam_tutorials.suite.plots import history_plot, save

HERE = Path(__file__).parent
LABELS = ["mesh", "executor"]
#: the postProcess tables of case/system/postProcess.yaml, at the field write times (0.005)
TABLES = [
    "postProcessing/maxU.csv",
    "postProcessing/magU_integral.csv",
    "postProcessing/p_err_max.csv",
    "postProcessing/p_err_integral.csv",
    "postProcessing/volume.csv",
]
SAMPLE_TIME = 0.01


def history(case: Path) -> pd.DataFrame:
    """The case's tables per write time, and the derived columns.

    ``maxU`` is the largest cell ``|U|``, the spurious current; ``p_err_max`` the largest
    ``|p - p_hydrostatic|`` relative to the hydrostatic pressure range (this repository's
    ``hydrostaticError`` node); ``magU_integral`` and ``p_err_integral`` the volume integrals
    of both, ``volume`` the mesh volume. Derived:

    * ``meanU``, ``p_err_mean`` -- the volume-weighted means of ``|U|`` and the pressure error;
    * ``maxU_max`` -- the largest ``maxU`` so far;
    * ``maxU_10ms`` -- the ``maxU`` at t = 0.01 (TwoPhaseFlow's results.csv; NaN before).
    """
    table = merged(case, TABLES)
    sampled = np.isclose(table["Time"], SAMPLE_TIME, rtol=0, atol=1e-9)
    return table.assign(
        meanU=table["magU_integral"] / table["volume"],
        p_err_mean=table["p_err_integral"] / table["volume"],
        maxU_max=table["maxU"].cummax(),
        maxU_10ms=table["maxU"].where(sampled).ffill(),
    )


def compare(
    runs: Annotated[Runs, "log.solver"],
    results: Annotated[Path, Out("results.csv")],
    histories: Annotated[Path, Out("histories.csv")],
) -> None:
    """Gather every run: its last row in results.csv, every row in histories.csv."""
    gather(runs, LABELS, history, results, histories)


def study(table: str) -> Study:
    cells = {"blocks": [{"cells": [param("n"), 1, param("n")]}]}
    controls = {"system/controlDict": {"executor": param("executor")}}
    runs = solve("incompressiblevofneon", controls, table)
    return Study(meshes(cells) >> runs >> compare, base_dir=HERE)


def charts(work: Path, references: dict[str, pd.DataFrame], out: Path) -> None:
    """``maxU``, ``meanU`` and ``p_err_mean`` over time per mesh and executor.

    TwoPhaseFlow's ``maxU`` at t = 0.01 of the run's meshes are black crosses on ``maxU``.
    """
    results = pd.read_csv(work / "results.csv")
    history = pd.read_csv(work / "histories.csv")
    history = history[history["Time"] > 0]
    fig = history_plot(history, "maxU", "max |U| [m/s]", LABELS)
    reference = references["twophaseflow"]
    reference = reference[reference["mesh"].isin(results["mesh"])]
    label = f"TwoPhaseFlow t = 0.01 ({', '.join(reference['mesh'])})"
    fig.axes[0].plot([0.01] * len(reference), reference["maxU_10ms"], "kx", label=label)
    fig.axes[0].legend(fontsize="small")
    save(fig, out / "maxU")
    save(history_plot(history, "meanU", "mean |U| [m/s]", LABELS), out / "meanU")
    label = "mean |p - p_hydrostatic| / range [-]"
    save(history_plot(history, "p_err_mean", label, LABELS), out / "p_err_mean")


if __name__ == "__main__":
    main(study, HERE)
