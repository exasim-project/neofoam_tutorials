"""Disc in uniform flow, TwoPhaseFlow's testsuite variant (testsuite/advection/test-discUniFlow).

A disc of radius 0.25 translated by U = (1, 0.5) from (0.5, 0.5) for t = 4 on 100 x 60
cells, maxAlphaCo 0.1. TwoPhaseFlow's advectorVoF on NeoFOAM (NeoN isoAdvector with
gradAlpha, NeoN MULES) for every method and executor of runs.csv, next to the stored
TwoPhaseFlow advectorVoF runs of the same schemes (reference/twophaseflow_*.csv).
"""

from pathlib import Path
from typing import Annotated

import matplotlib.pyplot as plt
import pandas as pd
from neofoam.tooling.casebuild import param
from neofoam.tooling.study import Out, Runs, Study

from neofoam_tutorials.metrics import table_errors
from neofoam_tutorials.study import gather, main, merged, meshes, solve
from neofoam_tutorials.suite.plots import save

HERE = Path(__file__).parent
LABELS = ["method", "mesh", "executor"]
#: as discUniFlow: the solver's tables, then the postProcess tables
TABLES = [
    "postProcessing/volumeFractionError/0/volumeFractionError.dat",
    "postProcessing/volumeFractionError/0/timing.dat",
    "postProcessing/Eshape.csv",
    "postProcessing/mass.csv",
    "postProcessing/mass0.csv",
    "postProcessing/alpha_min.csv",
    "postProcessing/alpha_max.csv",
]
COLOURS = {"isoAdvector": "C0", "MULES": "C1"}


def history(case: Path) -> pd.DataFrame:
    """The case's tables, with TwoPhaseFlow's Emass and Ebound derived from them."""
    return table_errors(merged(case, TABLES))


def compare(
    runs: Annotated[Runs, "log.solver"],
    results: Annotated[Path, Out("results.csv")],
    histories: Annotated[Path, Out("histories.csv")],
) -> None:
    """Gather every run: its last row in results.csv, every row in histories.csv."""
    gather(runs, LABELS, history, results, histories)


def study(table: str) -> Study:
    cells = {"blocks": [{"cells": [param("nx"), 1, param("nz")]}]}
    patches = {
        "system/controlDict": {"executor": param("executor")},
        "system/fvSolution": {"advectionScheme": param("method")},
    }
    runs = solve("advectorvof", patches, table)
    return Study(meshes(cells) >> runs >> compare, base_dir=HERE)


def _per_executor(ax: plt.Axes, results: pd.DataFrame, column: str) -> None:
    executors = list(dict.fromkeys(results["executor"]))
    for method, rows in results.groupby("method"):
        x = [executors.index(e) for e in rows["executor"]]
        ax.plot(x, rows[column], "o", color=COLOURS.get(method), label=method)
    ax.set_xticks(range(len(executors)), executors)
    ax.grid(True, alpha=0.3)


def charts(work: Path, references: dict[str, pd.DataFrame], out: Path) -> None:
    """E1 at t = 4 and the time per step, per executor; TwoPhaseFlow's runs dashed."""
    results = pd.read_csv(work / "results.csv")
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    _per_executor(axes[0], results, "Eshape")
    for name, reference in references.items():
        for _, row in reference.iterrows():
            axes[0].axhline(
                row["Eshape"],
                linestyle="--",
                color=COLOURS.get(row["method"], "k"),
                label=f"TwoPhaseFlow {row['method']} ({name})",
            )
    axes[0].set_ylabel("E1 at t = 4 [m$^3$]")
    axes[0].legend(fontsize="x-small")
    _per_executor(axes[1], results.assign(step_s=results["wall_s"] / results["steps"]), "step_s")
    axes[1].set_yscale("log")
    axes[1].set_ylabel("solver wall time per step [s]")
    axes[1].legend(fontsize="x-small")
    fig.tight_layout()
    save(fig, out / "E1_and_time")


if __name__ == "__main__":
    main(study, HERE)
