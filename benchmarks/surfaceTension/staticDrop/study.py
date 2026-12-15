"""Static drop: the parasitic currents of the Brackbill CSF surface tension.

NeoFOAM's stationaryDroplet case (test/solver/incompressibleVoFNeoN), a 2 mm water cylinder
in air at the centre of an 8 mm box, sigma 0.07, g = 0, MULES, 200 steps of 2e-5 to
t = 4e-3. The drop should stay at rest: what moves is the spurious current, and the pressure
jump should balance sigma/R. On every mesh of mesh.csv (R/dx = 5, 10, 20; deltaT 2e-5 is
0.57 of the capillary limit sqrt(rho_avg dx^3 / (2 pi sigma)) at n80: a finer mesh needs a
smaller deltaT) and executor of runs.csv; interFoam's jump (reference/interfoam.csv) is the
reference.
"""

from pathlib import Path
from typing import Annotated

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from foamlib import FoamFile
from neofoam.tooling.casebuild import param
from neofoam.tooling.study import Out, Runs, Study

from neofoam_tutorials.foam import PolyMesh
from neofoam_tutorials.study import gather, main, merged, meshes, solve
from neofoam_tutorials.suite.plots import MARKERS, history_plot, save

HERE = Path(__file__).parent
LABELS = ["mesh", "executor"]
#: case/system/postProcess.yaml, at the field write times (every 10th step)
TABLES = [
    "postProcessing/maxU.csv",
    "postProcessing/magU_integral.csv",
    "postProcessing/volume.csv",
    "postProcessing/p_inside.csv",
    "postProcessing/p_outside.csv",
    "postProcessing/water.csv",
]


def history(case: Path) -> pd.DataFrame:
    """The case's tables per write time, and the derived columns.

    ``maxU`` is the largest cell ``|U|``, the spurious current; ``magU_integral``, ``volume``
    the volume integral of ``|U|`` and the mesh volume; ``p_inside``, ``p_outside`` the mean
    ``p_rgh`` within ``r < R/2`` and beyond ``r > 3R/2`` of the cylinder axis; ``water``
    ``sum alpha V``. Derived, as NeoFOAM's ``test_stationaryDroplet_surface_tension``:

    * ``meanU`` -- the volume-weighted mean ``|U|``;
    * ``maxU_max`` -- the largest ``maxU`` so far;
    * ``Ca``, ``Ca_max`` -- the capillary numbers ``mu_drop |U|max / sigma`` of both;
    * ``dp`` -- the Laplace pressure ``p_inside - p_outside`` (g = 0: p_rgh is p);
    * ``sigma_R`` -- ``sigma / R``, ``R`` the radius of the water volume (``water`` over the
      extruded thickness); ``dp_err`` -- ``|dp / sigma_R - 1|``.

    The tables' selectors use the nominal R = 2 mm of ``setAlphaFieldDict``; on n20, n40,
    n80 they select the same cells as R of the water volume (0.3 ... 1 % smaller).
    """
    transport = FoamFile(case / "constant" / "transportProperties")
    drop = transport[transport["phases"][0]]
    sigma, mu = float(transport["sigma"]), float(drop["rho"]) * float(drop["nu"])
    axis = np.asarray(FoamFile(case / "system" / "setAlphaFieldDict")["direction"], dtype=float)
    axis /= np.linalg.norm(axis)
    thickness = float(np.ptp(PolyMesh.read(case).points @ axis))

    history = merged(case, TABLES)
    radius = np.sqrt(history["water"] / (np.pi * thickness))
    table = history.assign(
        meanU=history["magU_integral"] / history["volume"],
        maxU_max=history["maxU"].cummax(),
        Ca=mu * history["maxU"] / sigma,
        dp=history["p_inside"] - history["p_outside"],
        sigma_R=sigma / radius,
    )
    table["Ca_max"] = mu * table["maxU_max"] / sigma
    table["dp_err"] = (table["dp"] / table["sigma_R"] - 1.0).abs()
    return table


def compare(
    runs: Annotated[Runs, "log.solver"],
    results: Annotated[Path, Out("results.csv")],
    histories: Annotated[Path, Out("histories.csv")],
) -> None:
    """Gather every run: its last row in results.csv, every row in histories.csv."""
    gather(runs, LABELS, history, results, histories)


def study(table: str) -> Study:
    cells = {"blocks": [{"cells": [param("n"), param("n"), 1]}]}
    controls = {"system/controlDict": {"executor": param("executor")}}
    runs = solve("incompressiblevofneon", controls, table)
    return Study(meshes(cells) >> runs >> compare, base_dir=HERE)


def charts(work: Path, references: dict[str, pd.DataFrame], out: Path) -> None:
    """The spurious current over time, and the pressure jump against sigma/R per mesh.

    ``maxU`` and ``meanU`` per mesh and executor; the end time's Laplace pressure jump
    ``dp`` per mesh against ``sigma/R``, with interFoam's jump (n40) and the relative error
    ``dp_err``.
    """
    history = pd.read_csv(work / "histories.csv")
    history = history[history["Time"] > 0]
    save(history_plot(history, "maxU", "max |U| [m/s]", LABELS), out / "maxU")
    save(history_plot(history, "meanU", "mean |U| [m/s]", LABELS), out / "meanU")

    results = pd.read_csv(work / "results.csv")
    results = results.assign(n=results["mesh"].str.removeprefix("n").astype(int))
    fig, (jump, error) = plt.subplots(1, 2, figsize=(10, 4))
    for i, (executor, rows) in enumerate(results.sort_values("n").groupby("executor")):
        style = {"marker": MARKERS[i % len(MARKERS)], "markerfacecolor": "none"}
        jump.plot(rows["n"], rows["dp"], label=f"dp {executor}", **style)
        error.loglog(rows["n"], rows["dp_err"], label=executor, **style)
    rows = results.drop_duplicates("n").sort_values("n")
    jump.plot(rows["n"], rows["sigma_R"], "k--", label="sigma/R")
    interfoam = references["interfoam"].assign(n=lambda t: t["mesh"].str[1:].astype(int))
    jump.plot(interfoam["n"], interfoam["dp"], "kx", markersize=8, label="interFoam")
    jump.set_ylabel("pressure jump [Pa]")
    error.set_ylabel("|dp / (sigma/R) - 1| [-]")
    for ax in (jump, error):
        ax.set_xlabel("n (cells per side)")
        ax.grid(True, which="both", alpha=0.3)
        ax.legend(fontsize="small")
    fig.tight_layout()
    save(fig, out / "pressure_jump")


if __name__ == "__main__":
    main(study, HERE)
