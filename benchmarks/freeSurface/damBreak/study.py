"""Dam break: a collapsing water column under gravity alone.

NeoFOAM's damBreak tests (test/solver/incompressibleVoFNeoN: test_damBreak_comparison, sigma
0, fixed deltaT 1e-3; test_damBreak_adaptive_time_step, maxCo = maxAlphaCo = 1), the OpenFOAM
tutorial with the column a = 0.1461 wide and 2a high (Martin & Moyce's n^2 = 2), to t = 0.2,
on every mesh of mesh.csv (the tutorial's five blocks, x2 each refined twice; x4 is cells x 4
in every block), time step and executor of runs.csv. The surge front against

- reference/martin_moyce.csv: Martin & Moyce (1952), Phil. Trans. R. Soc. A 244, 312-324,
  Table 2 (rectangular section, n^2 = 2): Z = z/a at T = n t sqrt(g/a), the mean of the
  a = 1 1/8 in. (T_a28mm) and a = 2 1/4 in. (T_a57mm) runs, each run's T shifted to 1.19 at
  Z = 1.44; valid until the front reaches the obstacle at x = 0.292 (Z = 2.0);
- reference/interfoam_front.csv (the front at the write times, the postProcess.yaml
  definition) and interfoam_time_steps.csv (the adaptive deltaT per step): native interFoam
  of OpenFOAM-v2406 on this case/ per mesh and time step (blockMesh, setFields with the
  tutorial's setFieldsDict box, interFoam).
"""

import runpy
from pathlib import Path
from typing import Annotated, Any

import numpy as np
import pandas as pd
from foamlib import FoamFile
from neofoam.tooling.casebuild import param
from neofoam.tooling.study import Out, Runs, Study

from neofoam_tutorials.study import gather, main, merged, meshes, solve
from neofoam_tutorials.suite.plots import history_plot, save

HERE = Path(__file__).parent
LABELS = ["time_step", "mesh", "executor"]
TIME_STEPS = {"no": "fixed", "yes": "adaptive"}
#: case/system/postProcess.yaml: the front every step, the water at the field write times
TABLES = ["postProcessing/front.csv", "postProcessing/water.csv"]
Z_LAST_BEFORE_OBSTACLE = 1.89
BY = ["mesh", "executor"]
#: the case's column (system/setAlphaField.py) and g, for interFoam's front
WIDTH, HEIGHT, G = 0.1461, 0.292, 9.81
OBSTACLE_Z = 0.292 / WIDTH
INTERFOAM_MARKERS = {"x1": "kx", "x2": "k+"}
INTERFOAM_LINES = {"x1": "k--", "x2": "k:"}


def history(case: Path) -> pd.DataFrame:
    """The case's tables per time step, and the derived columns.

    ``front`` is the largest x of the bottom cells' centres with alpha > 0.5, every step;
    ``water`` is ``sum alpha V`` at the field write times. Derived:

    * ``Z``, ``T`` -- Martin & Moyce's non-dimensional front ``x/a`` and time
      ``n t sqrt(g/a)``, ``a`` the column's width and ``n^2 a`` its height
      (``COLUMN`` of ``system/setAlphaField.py``), ``g`` of ``constant/g``;
    * ``deltaT``, ``steps`` -- the time step and the number of steps so far;
    * ``T_Z189`` -- ``T`` when the front first reaches Z = 1.89, Martin & Moyce's last
      point before the obstacle (NaN before);
    * ``water_change`` -- the water volume relative to the first written one, minus 1.
    """
    width, height, _ = runpy.run_path(str(case / "system" / "setAlphaField.py"))["COLUMN"][1]
    g = float(np.linalg.norm(FoamFile(case / "constant" / "g")["value"]))
    history = merged(case, TABLES)
    time = history["Time"].to_numpy()
    table = history.assign(
        Z=history["front"] / width,
        T=time * np.sqrt(g * height) / width,
        deltaT=np.diff(time, prepend=0.0),
        steps=np.cumsum(time > 0),
        water_change=history["water"] / history["water"].dropna().iloc[0] - 1.0,
    )
    reached = table["T"].where(table["Z"] >= Z_LAST_BEFORE_OBSTACLE)
    table["T_Z189"] = reached.cummin().ffill()
    return table


def compare(
    runs: Annotated[Runs, "log.solver"],
    results: Annotated[Path, Out("results.csv")],
    histories: Annotated[Path, Out("histories.csv")],
) -> None:
    """Gather every run; its time step named ``fixed`` or ``adaptive``."""
    named = [each | {"time_step": TIME_STEPS[each["adjustTimeStep"]]} for each in runs]
    gather(named, LABELS, history, results, histories)


def study(table: str) -> Study:
    left, obstacle, right = param("nx_left"), param("nx_obstacle"), param("nx_right")
    lower, upper = param("ny_lower"), param("ny_upper")
    blocks = [(left, lower), (right, lower), (left, upper), (obstacle, upper), (right, upper)]
    cells = {"blocks": [{"cells": [x, y, 1]} for x, y in blocks]}
    controls = {
        "system/controlDict": {
            "executor": param("executor"),
            "adjustTimeStep": param("adjustTimeStep"),
        }
    }
    runs = solve("incompressiblevofneon", controls, table)
    return Study(meshes(cells) >> runs >> compare, base_dir=HERE)


def _front(history: pd.DataFrame, time_step: str, references: dict[str, pd.DataFrame]) -> Any:
    fig = history_plot(history.assign(Time=history["T"]), "Z", "front Z = x/a [-]", BY, False)
    ax = fig.axes[0]
    experiment = references["martin_moyce"]
    ax.plot(experiment["T_a57mm"], experiment["Z"], "ks", label="Martin & Moyce, a = 57 mm")
    ax.plot(experiment["T_a28mm"], experiment["Z"], "ko", label="Martin & Moyce, a = 28 mm")
    interfoam = references["interfoam_front"]
    for mesh, rows in interfoam[interfoam["time_step"] == time_step].groupby("mesh"):
        if mesh in set(history["mesh"]):
            t = rows["Time"] * np.sqrt(G * HEIGHT) / WIDTH
            ax.plot(t, rows["front"] / WIDTH, INTERFOAM_MARKERS[mesh], label=f"interFoam {mesh}")
    ax.axhline(OBSTACLE_Z, color="grey", linestyle=":", label="obstacle")
    ax.set_xlim(0, history["T"].max())
    ax.set_ylim(0.9, 2.2)
    ax.set_xlabel("T = n t sqrt(g/a) [-]")
    ax.set_title(f"{time_step} time step")
    ax.legend(fontsize="small")
    return fig


def _time_steps(history: pd.DataFrame, interfoam: pd.DataFrame) -> Any:
    fig = history_plot(history, "deltaT", "deltaT [s]", BY, False)
    ax = fig.axes[0]
    for mesh, rows in interfoam.groupby("mesh"):
        if mesh in set(history["mesh"]):
            ax.plot(
                rows["Time"],
                rows["deltaT"],
                INTERFOAM_LINES[mesh],
                linewidth=1,
                label=f"interFoam {mesh}",
            )
    ax.legend(fontsize="small")
    return fig


def charts(work: Path, references: dict[str, pd.DataFrame], out: Path) -> None:
    """The surge front against the experiment and interFoam per time step, and deltaT.

    ``front_<time_step>``: Martin & Moyce's front ``Z`` over ``T`` per mesh and executor,
    with the experiment's means and interFoam's front at the write times (scaled as
    :func:`history` does), the obstacle at Z = 2; ``deltaT``: the adaptive time step
    against interFoam's.
    """
    history = pd.read_csv(work / "histories.csv")
    for time_step, rows in history.groupby("time_step"):
        save(_front(rows, time_step, references), out / f"front_{time_step}")
    adaptive = history[(history["time_step"] == "adaptive") & (history["Time"] > 0)]
    if not adaptive.empty:
        save(_time_steps(adaptive, references["interfoam_time_steps"]), out / "deltaT")


if __name__ == "__main__":
    main(study, HERE)
