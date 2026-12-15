"""pitzDaily: OpenFOAM's simpleFoam tutorial (incompressible/simpleFoam/pitzDaily).

The backward-facing step of Pitz & Daily (1983), AIAA J. 21(11), 1565-1570: step height
h = 25.4 mm, inlet U = 10 m/s, nu = 1e-5 (Re_h = 25400), k-epsilon with wall functions.
NeoFOAM's tutorial pitzDaily_steady: plain SIMPLE (consistent no) with p 0.3 / U 0.7
relaxation (the upstream tutorial is SIMPLEC), here 1500 iterations (NeoN has no
residualControl), on every mesh of mesh.csv (the cells of the tutorial's five blocks;
coarse halves them, 13 / 14 for 25 / 27) and executor of runs.csv. Compared with
OpenFOAM-v2406 simpleFoam on the same case and meshes (reference/openfoam*.csv, stored) and,
loosely, with the measured reattachment length.

Not NeoFOAM's postProcess: the residuals come from the log (its residuals source reads the
fvMesh's solverPerformanceDict, which NeoN's Ginkgo solves never fill), and the reattachment
length interpolates the lower wall's near-wall Ux at the wall faces' x (its patch source
cannot sample a NeoN field), so :func:`history` reads U.
"""

import re
from pathlib import Path
from typing import Annotated

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from foamlib import FoamFile
from neofoam.tooling.casebuild import param
from neofoam.tooling.study import Out, Runs, Study

from neofoam_tutorials.charts import MARKERS, history_plot, save
from neofoam_tutorials.foam import PolyMesh, read_internal_field
from neofoam_tutorials.study import gather, main, merged, meshes, solve, stacked, time_directories

HERE = Path(__file__).parent
LABELS = ["mesh", "executor"]
BY = ["mesh", "executor"]
STEP = 0.0254  # step height h [m]: the lower wall drops from y = 0 to -h at x = 0
LENGTH = 0.206  # the straight channel downstream of the step, 0 < x < LENGTH
STATIONS = (1, 3, 5, 7)  # profile stations x / h
PROFILE_Y = np.linspace(-STEP, STEP, 41)
U_INLET = 10.0
#: the tutorial's residualControl (initial residuals)
TOLERANCE = {"Ux": 1e-3, "Uy": 1e-3, "p": 1e-2, "k": 1e-3, "epsilon": 1e-3}
OPENFOAM_PROFILES = HERE / "reference" / "openfoam_profiles.csv"
SOLVING = re.compile(r"Solving for (\w+), Initial residual = ([^,]+)")
CLOCK = re.compile(r"ClockTime = (\S+) s")


def residuals(log: Path) -> pd.DataFrame:
    """One row per SIMPLE iteration: the initial residuals and the clock time."""
    rows: list[dict[str, float]] = []
    for line in log.read_text().splitlines():
        solving = SOLVING.search(line)
        if solving:
            if solving.group(1) == "Ux":
                rows.append({"Time": len(rows) + 1.0})
            if rows:
                rows[-1][f"{solving.group(1)}_res"] = float(solving.group(2))
        clock = CLOCK.search(line)
        if clock and rows:
            rows[-1]["clock_s"] = float(clock.group(1))
    table = pd.DataFrame(rows)
    return table[["Time", *(f"{f}_res" for f in TOLERANCE), "clock_s"]]


def converged_at(table: pd.DataFrame) -> float:
    met = np.all([table[f"{f}_res"] < tol for f, tol in TOLERANCE.items()], axis=0)
    return float(table["Time"][met].iloc[0]) if met.any() else float("nan")


def lower_wall(case: Path, mesh: PolyMesh) -> tuple[np.ndarray, np.ndarray]:
    """The lower wall's faces at y = -h downstream of the step: their x and owner cells."""
    patches = dict(FoamFile(case / "constant" / "polyMesh" / "boundary")[None])
    start, n = patches["lowerWall"]["startFace"], patches["lowerWall"]["nFaces"]
    faces = np.arange(start, start + n)
    centres = mesh.face_centres[faces]
    keep = (centres[:, 0] > 0) & (centres[:, 0] < LENGTH) & np.isclose(centres[:, 1], -STEP)
    order = np.argsort(centres[keep, 0])
    return centres[keep, 0][order], mesh.owner[faces[keep]][order]


def reattachment(x: np.ndarray, ux: np.ndarray) -> float:
    """The most downstream x where ``ux`` turns from negative to positive."""
    turns = np.flatnonzero((ux[:-1] < 0) & (ux[1:] >= 0))
    if len(turns) == 0:
        return float("nan")
    i = turns[-1]
    return float(x[i] - ux[i] * (x[i + 1] - x[i]) / (ux[i + 1] - ux[i]))


def profile(centres: np.ndarray, ux: np.ndarray, x: float) -> np.ndarray:
    """``Ux`` on :data:`PROFILE_Y` at ``x`` in the channel downstream of the step."""
    channel = np.flatnonzero((centres[:, 0] > 0) & (centres[:, 0] < LENGTH))
    # a column's centres differ in x by round-off (the cells are not exact rectangles):
    # columns are the runs of the sorted x without a gap above 1 um
    by_x = channel[np.argsort(centres[channel, 0])]
    starts = np.flatnonzero(np.diff(centres[by_x, 0]) > 1e-6) + 1
    columns = np.split(by_x, starts)
    xs = np.array([centres[cells, 0].mean() for cells in columns])
    i = int(np.clip(np.searchsorted(xs, x) - 1, 0, len(xs) - 2))
    values = []
    for cells in columns[i : i + 2]:
        cells = cells[np.argsort(centres[cells, 1])]
        y = np.concatenate([[-STEP], centres[cells, 1], [STEP]])
        values.append(np.interp(PROFILE_Y, y, np.concatenate([[0.0], ux[cells], [0.0]])))
    weight = (x - xs[i]) / (xs[i + 1] - xs[i])
    return (1 - weight) * values[0] + weight * values[1]


def profiles(centres: np.ndarray, ux: np.ndarray) -> pd.DataFrame:
    return pd.concat(
        [
            pd.DataFrame({"x_h": n, "y": PROFILE_Y, "Ux": profile(centres, ux, n * STEP)})
            for n in STATIONS
        ],
        ignore_index=True,
    )


def profile_error(table: pd.DataFrame, n_cells: int) -> float:
    if not OPENFOAM_PROFILES.is_file():
        return float("nan")
    stored = pd.read_csv(OPENFOAM_PROFILES)
    stored = stored[stored["nCells"] == n_cells]
    if stored.empty:
        return float("nan")
    errors = []
    for n in STATIONS:
        diff = table[table["x_h"] == n]["Ux"].to_numpy() - stored[stored["x_h"] == n]["Ux"]
        errors.append(np.sqrt(np.mean(diff.to_numpy() ** 2)) / U_INLET)
    return float(max(errors))


def _written(case: Path) -> list[Path]:
    """The time directories with a ``U`` after the start."""
    return [t for t in time_directories(case) if float(t.name) != 0 and (t / "U").is_file()]


def history(case: Path) -> pd.DataFrame:
    """The metrics per SIMPLE iteration (``Time``).

    From the log (NeoN's and OpenFOAM's print the same lines): ``Ux_res``, ``Uy_res``,
    ``p_res``, ``k_res``, ``epsilon_res`` -- the initial residuals (NeoN also solves the
    empty direction Uz: not used); ``clock_s`` -- the ``ClockTime`` (whole seconds).

    Of the whole run (every row): ``iterations`` -- the first iteration whose residuals all
    meet the tutorial's ``residualControl`` (:data:`TOLERANCE`), NaN if none does;
    ``wall_s`` the last ``ClockTime``, ``time_per_iteration_s`` = wall_s / iterations run;
    ``nCells``.

    At the written iterations (forward filled), from ``U``:

    * ``x_r``, ``x_r_h`` -- the reattachment length: the most downstream x where the ``Ux``
      of the lower wall's cells downstream of the step (x > 0, the wall at y = -h) changes
      from negative to positive, linear between the faces, and the same over h;
    * ``Umin_xh<N>`` -- the smallest ``Ux / U_inlet`` (the backflow) on the profile at
      x / h = N (:data:`STATIONS`);
    * ``profile_err`` -- the largest, over the stations, RMS of ``(Ux - Ux_OpenFOAM) /
      U_inlet`` against OpenFOAM's profile on the same mesh (``reference/
      openfoam_profiles.csv``, rows of the same ``nCells``; NaN without).

    A profile at x is linear in x between the two cell columns of the channel downstream of
    the step next to it (they are straight: the blocks' x-edges have one grading), then
    linear in y through the column's cell centres and the walls' no-slip.
    """
    mesh = PolyMesh.read(case)
    centres, n = mesh.cell_centres, mesh.n_cells
    wall_x, wall_cells = lower_wall(case, mesh)

    table = residuals(case / "log.solver")
    table["iterations"] = converged_at(table)
    table["wall_s"] = table["clock_s"].iloc[-1]
    table["time_per_iteration_s"] = table["wall_s"] / len(table)
    table["nCells"] = float(n)
    for time in _written(case):
        ux = read_internal_field(time / "U", n)[:, 0]
        final = profiles(centres, ux)
        x_r = reattachment(wall_x, ux[wall_cells])
        row = table["Time"] == float(time.name)
        table.loc[row, "x_r"] = x_r
        table.loc[row, "x_r_h"] = x_r / STEP
        for station in STATIONS:
            minimum = final[final["x_h"] == station]["Ux"].min() / U_INLET
            table.loc[row, f"Umin_xh{station}"] = minimum
        table.loc[row, "profile_err"] = profile_error(final, n)
    columns = ["x_r", "x_r_h", *(f"Umin_xh{s}" for s in STATIONS), "profile_err"]
    table[columns] = table[columns].ffill()
    return merged(case, [table])


def final_profile(case: Path) -> pd.DataFrame:
    """The Ux profiles (``x_h, y, Ux``) of the last written iteration, with ``nCells``."""
    mesh = PolyMesh.read(case)
    ux = read_internal_field(_written(case)[-1] / "U", mesh.n_cells)[:, 0]
    return profiles(mesh.cell_centres, ux).assign(nCells=mesh.n_cells)


def compare(
    runs: Annotated[Runs, "log.solver"],
    results: Annotated[Path, Out("results.csv")],
    histories: Annotated[Path, Out("histories.csv")],
    final: Annotated[Path, Out("profiles.csv")],
) -> None:
    """Gather every run, and the final Ux profiles of every run."""
    gather(runs, LABELS, history, results, histories)
    stacked(runs, LABELS, final_profile).to_csv(final, index=False, float_format="%.17g")


def study(table: str) -> Study:
    inlet, channel, outlet = param("nx_inlet"), param("nx_channel"), param("nx_outlet")
    lower, upper = param("ny_lower"), param("ny_upper")
    blocks = [(inlet, upper), (channel, lower), (channel, upper), (outlet, lower), (outlet, upper)]
    cells = {"blocks": [{"cells": [x, y, 1]} for x, y in blocks]}
    controls = {"system/controlDict": {"executor": param("executor")}}
    runs = solve("incompressiblefluidneon", controls, table)
    return Study(meshes(cells) >> runs >> compare, base_dir=HERE)


def profiles_plot(
    results: pd.DataFrame, computed: pd.DataFrame, openfoam: pd.DataFrame
) -> plt.Figure:
    fig, axes = plt.subplots(1, len(STATIONS), figsize=(12, 4.5), sharey=True)
    first = results[results["executor"] == results["executor"].iloc[0]]
    for row in first.itertuples(index=False):
        profile = computed[computed["case"] == row.case]
        stored = openfoam[openfoam["nCells"] == profile["nCells"].iloc[0]]
        for ax, station in zip(axes, STATIONS):
            ours = profile[profile["x_h"] == station]
            (line,) = ax.plot(ours["Ux"] / U_INLET, ours["y"] / STEP, label=f"{row.case}")
            theirs = stored[stored["x_h"] == station]
            ax.plot(
                theirs["Ux"] / U_INLET,
                theirs["y"] / STEP,
                "--",
                color=line.get_color(),
                alpha=0.8,
                label=f"OpenFOAM {row.mesh}",
            )
    for ax, station in zip(axes, STATIONS):
        ax.axvline(0, color="grey", linewidth=0.5)
        ax.set(title=f"x / h = {station}", xlabel="Ux / U_inlet [-]")
        ax.grid(True, alpha=0.3)
    axes[0].set_ylabel("y / h [-]")
    axes[-1].legend(fontsize="small")
    fig.tight_layout()
    return fig


def reattachment_plot(results: pd.DataFrame, references: dict[str, pd.DataFrame]) -> plt.Figure:
    fig, ax = plt.subplots(figsize=(6, 4.5))
    meshes = list(dict.fromkeys(results["mesh"]))
    for i, (executor, rows) in enumerate(results.groupby("executor")):
        x = [meshes.index(m) + 0.1 * (i - 1) for m in rows["mesh"]]
        ax.plot(x, rows["x_r_h"], MARKERS[i], markerfacecolor="none", label=executor)
    openfoam = references["openfoam"].set_index("mesh").reindex(meshes)
    ax.plot(range(len(meshes)), openfoam["x_r_h"], "k_", markersize=20, label="OpenFOAM")
    measured = float(references["pitz_daily_1983"]["x_r_h"].iloc[0])
    ax.axhline(measured, color="grey", linestyle=":", label="Pitz & Daily 1983")
    ax.set_xticks(range(len(meshes)), meshes)
    ax.set(xlabel="mesh", ylabel="reattachment length x_r / h [-]")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize="small")
    fig.tight_layout()
    return fig


def wall_time_plot(results: pd.DataFrame) -> plt.Figure:
    fig, ax = plt.subplots(figsize=(6, 4.5))
    meshes = list(dict.fromkeys(results["mesh"]))
    for i, (executor, rows) in enumerate(results.groupby("executor")):
        x = [meshes.index(m) for m in rows["mesh"]]
        ax.semilogy(x, rows["wall_s"], marker=MARKERS[i], markerfacecolor="none", label=executor)
    ax.set_xticks(range(len(meshes)), meshes)
    ax.set(xlabel="mesh", ylabel="wall time of the run [s]")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend(fontsize="small")
    fig.tight_layout()
    return fig


def charts(work: Path, references: dict[str, pd.DataFrame], out: Path) -> None:
    """The velocity profiles against OpenFOAM, the residuals, the run time.

    * ``profiles`` -- Ux / U_inlet over y at x / h = 1, 3, 5, 7 per mesh (the first executor;
      the others agree), with OpenFOAM's on the same mesh dashed black;
    * ``residuals`` -- the initial residuals of Ux and p over the iterations per case, the
      tutorial's tolerances dotted;
    * ``reattachment`` -- x_r / h per mesh and executor, with OpenFOAM's and the measured;
    * ``wall_time`` -- the wall time of the 1500 iterations per mesh and executor.
    """
    results = pd.read_csv(work / "results.csv")
    computed = pd.read_csv(work / "profiles.csv")
    save(profiles_plot(results, computed, references["openfoam_profiles"]), out / "profiles")
    history = pd.read_csv(work / "histories.csv")
    fig = history_plot(history, "Ux_res", "initial residual", BY)
    ax = fig.axes[0]
    for i, (_, rows) in enumerate(history.sort_values("Time").groupby(BY)):
        ax.plot(rows["Time"], rows["p_res"], color=ax.lines[i].get_color(), linestyle="--")
    ax.axhline(1e-3, color="grey", linestyle=":")
    ax.axhline(1e-2, color="grey", linestyle=":")
    for line in ax.lines:
        line.set_marker("")
    ax.set(xlabel="SIMPLE iteration", title="Ux (solid) and p (dashed)")
    ax.legend(ax.lines[: len(ax.lines) // 2 - 1], [" ".join(k) for k, _ in history.groupby(BY)])
    save(fig, out / "residuals")
    save(reattachment_plot(results, references), out / "reattachment")
    save(wall_time_plot(results), out / "wall_time")


if __name__ == "__main__":
    main(study, HERE)
