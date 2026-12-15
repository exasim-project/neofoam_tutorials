"""Circle reconstruction on hex meshes (arXiv 1801.05382 sec. 4.1.1, numufoam's circle).

TwoPhaseFlow's reconstructInterface on NeoFOAM on every mesh of mesh.csv, executor and
scheme (method) of runs.csv. The preprocess tools write the 10 samples of the circle into
the time directories 1 ... 10 (case/system/preprocess.yaml); the errors are TwoPhaseFlow's
reconstructionError against the exact circle, its stored table (reference/twophaseflow.csv)
the reference.
"""

from pathlib import Path
from typing import Annotated

import pandas as pd
from neofoam.tooling.casebuild import param
from neofoam.tooling.study import Out, Runs, Study

from neofoam_tutorials.study import gather, main, merged, meshes, solve
from neofoam_tutorials.suite.plots import error_plot, save, timing_plot

HERE = Path(__file__).parent
LABELS = ["mesh", "executor", "method"]
#: the samples of case/system/preprocess.yaml, in the time directories 1 ... 10
SAMPLES = [f"{i}/" for i in range(1, 11)]
TABLES = [
    "postProcessing/reconstructionError/0/error.dat",
    "postProcessing/reconstructionError/0/timing.dat",
]
NORMS = ("LNormalInf", "LNormal1", "LCentreInf", "LCentre1")


def history(case: Path) -> pd.DataFrame:
    """The solver's error and timing tables."""
    return merged(case, TABLES)


def compare(
    runs: Annotated[Runs, "log.solver"],
    results: Annotated[Path, Out("results.csv")],
    histories: Annotated[Path, Out("histories.csv")],
) -> None:
    """Gather every run: its last row in results.csv, every row in histories.csv."""
    gather(runs, LABELS, history, results, histories)


def study(table: str) -> Study:
    cells = {"blocks": [{"cells": [param("n"), 1, param("n")]}]}
    patches = {
        "system/controlDict": {"executor": param("executor")},
        "system/fvSolution": {"solvers.alpha1.reconstructionScheme": param("method")},
    }
    runs = solve("reconstructinterface", patches, table, takes=SAMPLES)
    return Study(meshes(cells, outputs=SAMPLES) >> runs >> compare, base_dir=HERE)


def charts(work: Path, references: dict[str, pd.DataFrame], out: Path) -> None:
    """The error norms, k1 and the solver wall time vs n.

    TwoPhaseFlow's stored table is the dashed reference of the error plot (it holds no
    timings: its k1 is CPU time with 1 ms resolution).
    """
    results = pd.read_csv(work / "results.csv")
    results = results.assign(n=results["mesh"].str.removeprefix("n").astype(int))
    reference = references["twophaseflow"].rename(columns={"resolution": "n"})
    reference = reference[reference["method"].isin(results["method"])]
    reference = reference[reference["n"].isin(results["n"])]
    save(error_plot(results, NORMS, reference, "TwoPhaseFlow"), out / "errors")
    save(timing_plot(results, "k1", "reconstruction time per sample, k1"), out / "k1")
    save(timing_plot(results, "wall_s", "solver wall time"), out / "wall")


if __name__ == "__main__":
    main(study, HERE)
