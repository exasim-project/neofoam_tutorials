"""Lid-driven cavity at Re = 100.

The unit square, lid U = (1 0 0), nu = 0.01 (OpenFOAM's icoFoam cavity has a 0.1 m square,
Re = 10), laminar, PISO (2 correctors) with Gauss linear, adaptive time step (Co 0.5) to
t = 20, the steady state; NeoFOAM's incompressibleFluidNeoN on every mesh of mesh.csv
(OpenFOAM's tutorial: 20 x 20; Ghia: 129 x 129) and executor of runs.csv. The centreline
velocities are compared with Ghia, Ghia & Shin (1982), J. Comput. Phys. 48, 387-411, Tables I
and II, Re = 100 (reference/ghia1982.csv), and with OpenFOAM's icoFoam on the same case
(reference/icofoam.csv, stored).
"""

import re
from pathlib import Path
from typing import Annotated

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from neofoam.tooling.casebuild import param
from neofoam.tooling.study import Out, Runs, Study

from neofoam_tutorials.charts import error_plot, save, timing_plot
from neofoam_tutorials.study import (
    gather,
    main,
    merged,
    meshes,
    read_post_process,
    solve,
    stacked,
)

HERE = Path(__file__).parent
LABELS = ["mesh", "executor"]
GHIA = HERE / "reference" / "ghia1982.csv"
CLOCK = re.compile(r"ClockTime = (\S+) s")
BY = ["executor"]


def centreline(
    centres: np.ndarray, values: np.ndarray, across: int
) -> tuple[np.ndarray, np.ndarray]:
    """The positions along the line ``centres[:, across] = 0.5`` and ``values`` on it.

    Per cell row (the cells of one position along the line), linear across between the
    row's cells next to the line; any subset of the cells holding them will do.
    """
    along = 1 - across
    positions = np.round(centres[:, along], 12)
    offsets = np.round(centres[:, across], 12)
    stations = np.unique(positions)
    line = []
    for station in stations:
        row = np.flatnonzero(positions == station)
        row = row[np.argsort(offsets[row])]
        line.append(np.interp(0.5, offsets[row], values[row]))
    return stations, np.array(line)


def centrelines(
    centres: np.ndarray, u: np.ndarray, across: tuple[np.ndarray, np.ndarray] | None = None
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """``(y, u(0.5, y), x, v(x, 0.5))`` through the cell centres and the walls.

    ``centres``, ``u``: the cells next to the vertical line (or all); ``across``: the
    centres and ``u`` of the cells next to the horizontal one (default: the same).
    """
    centres_h, u_h = across if across is not None else (centres, u)
    ys, u_line = centreline(centres, u[:, 0], across=0)
    xs, v_line = centreline(centres_h, u_h[:, 1], across=1)
    y = np.concatenate([[0.0], ys, [1.0]])
    x = np.concatenate([[0.0], xs, [1.0]])
    return y, np.concatenate([[0.0], u_line, [1.0]]), x, np.concatenate([[0.0], v_line, [0.0]])


def _cells(table: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """A ``rows`` table's cell centres and ``U``."""
    return table[["x", "y", "z"]].to_numpy(), table[["U_0", "U_1", "U_2"]].to_numpy()


def profiles(case: Path) -> dict[float, pd.DataFrame]:
    """The centreline profiles ``y, u, x, v`` at every write time.

    The values are linear in x (y) between the two cell columns (rows) next to the line,
    then linear in y (x) through the cell centres and the walls' values (the lid u = 1,
    else 0) -- the mesh is a uniform blockMesh. The cells are those of the ``u_vertical``
    and ``v_horizontal`` tables (``case/system/postProcess.yaml``: the cell columns, rows,
    next to the line, every write time).
    """
    post = case / "postProcessing"
    vertical = read_post_process(post / "u_vertical.csv").groupby("Time")
    horizontal = read_post_process(post / "v_horizontal.csv").groupby("Time")
    return {
        float(time): pd.DataFrame(
            dict(zip("yuxv", centrelines(*_cells(cells), _cells(horizontal.get_group(time)))))
        )
        for time, cells in vertical
    }


def run_times(log: Path) -> dict[str, float]:
    text = log.read_text()
    steps = text.count("Courant Number")
    clock = CLOCK.findall(text)
    wall = float(clock[-1]) if clock else float("nan")
    return {"steps": steps, "wall_s": wall, "time_per_step_s": wall / max(steps, 1)}


def errors(case: Path) -> pd.DataFrame:
    """The centreline errors against Ghia per write time, and the run's times.

    * ``u_L2``, ``u_Linf`` -- the RMS and the largest ``|u - u_Ghia|`` along the vertical
      centreline x = 0.5, at Ghia, Ghia & Shin's (1982, Table I, Re = 100) 15 interior y;
    * ``v_L2``, ``v_Linf`` -- the same of ``v`` along the horizontal centreline y = 0.5
      (Table II);
    * ``h`` -- the cell size ``1 / cells per side``;
    * ``steps``, ``wall_s``, ``time_per_step_s`` -- of the whole run, from ``log.solver``
      (the steps' ``Courant Number`` lines, the last ``ClockTime``: whole seconds).
    """
    ghia = pd.read_csv(GHIA).iloc[1:-1]  # the interior points; the ends are the walls
    times = run_times(case / "log.solver")
    rows = []
    for time, profile in profiles(case).items():
        du = np.interp(ghia["y"], profile["y"], profile["u"]) - ghia["u"]
        dv = np.interp(ghia["x"], profile["x"], profile["v"]) - ghia["v"]
        rows.append(
            {
                "Time": time,
                "u_L2": float(np.sqrt(np.mean(du**2))),
                "u_Linf": float(np.abs(du).max()),
                "v_L2": float(np.sqrt(np.mean(dv**2))),
                "v_Linf": float(np.abs(dv).max()),
                "h": 1.0 / (len(profile) - 2),
                **times,
            }
        )
    return pd.DataFrame(rows)


def history(case: Path) -> pd.DataFrame:
    """:func:`errors`, then the postProcess tables ``maxU`` and ``dU``.

    ``dU`` is the largest cell ``|U(t) - U(t_prev)|`` since the previous write, the
    distance to the steady state.
    """
    return merged(case, [errors(case), "postProcessing/maxU.csv", "postProcessing/dU.csv"])


def final_profile(case: Path) -> pd.DataFrame:
    """The centreline profiles at the last write time."""
    return list(profiles(case).values())[-1]


def compare(
    runs: Annotated[Runs, "log.solver"],
    results: Annotated[Path, Out("results.csv")],
    histories: Annotated[Path, Out("histories.csv")],
    final: Annotated[Path, Out("profiles.csv")],
) -> None:
    """Gather every run, and the final centreline profiles of every run."""
    gather(runs, LABELS, history, results, histories)
    stacked(runs, LABELS, final_profile).to_csv(final, index=False, float_format="%.17g")


def study(table: str) -> Study:
    cells = {"blocks": [{"cells": [param("n"), param("n"), 1]}]}
    controls = {"system/controlDict": {"executor": param("executor")}}
    runs = solve("incompressiblefluidneon", controls, table)
    return Study(meshes(cells) >> runs >> compare, base_dir=HERE)


def profiles_plot(results: pd.DataFrame, stored: pd.DataFrame, ghia: pd.DataFrame) -> plt.Figure:
    fig, (left, right) = plt.subplots(1, 2, figsize=(10, 4.5))
    first = results[results["executor"] == results["executor"].iloc[0]]
    for row in first.itertuples(index=False):
        profile = stored[stored["case"] == row.case]
        label = f"{row.mesh} {row.executor}"
        left.plot(profile["u"], profile["y"], label=label)
        right.plot(profile["x"], profile["v"], label=label)
    left.plot(ghia["u"], ghia["y"], "ko", markerfacecolor="none", label="Ghia et al. 1982")
    right.plot(ghia["x"], ghia["v"], "ko", markerfacecolor="none", label="Ghia et al. 1982")
    left.set(xlabel="u at x = 0.5 [m/s]", ylabel="y [m]", title="vertical centreline")
    right.set(xlabel="x [m]", ylabel="v at y = 0.5 [m/s]", title="horizontal centreline")
    for ax in (left, right):
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize="small")
    fig.tight_layout()
    return fig


def charts(work: Path, references: dict[str, pd.DataFrame], out: Path) -> None:
    """The centreline profiles against Ghia, the errors, the run times.

    * ``profiles`` -- u(0.5, y) and v(x, 0.5) of each mesh (the first executor; the others
      agree), with Ghia et al. (1982) as black circles;
    * ``error_vs_n`` -- the L2 and Linf centreline errors against Ghia over n, with
      OpenFOAM's icoFoam on the same meshes dashed black;
    * ``wall_time``, ``time_per_step`` -- the run's wall time and wall time per step over n.
    """
    results = pd.read_csv(work / "results.csv")
    results = results.assign(n=(1.0 / results["h"]).round().astype(int))
    stored = pd.read_csv(work / "profiles.csv")
    save(profiles_plot(results, stored, references["ghia1982"]), out / "profiles")
    icofoam = references["icofoam"]
    icofoam = icofoam.assign(n=icofoam["mesh"].str[1:].astype(int))
    columns = ["u_L2", "u_Linf", "v_L2", "v_Linf"]
    fig = error_plot(results, columns, icofoam, "OpenFOAM icoFoam", by=BY)
    for ax in fig.axes:
        ax.set_ylabel(f"{ax.get_title()} against Ghia [m/s]")
    save(fig, out / "error_vs_n")
    save(timing_plot(results, "wall_s", "wall time", by=BY), out / "wall_time")
    per_step = timing_plot(results, "time_per_step_s", "wall time per step", by=BY)
    save(per_step, out / "time_per_step")


if __name__ == "__main__":
    main(study, HERE)
