"""windAroundBuildings' metrics per SIMPLE iteration, from ``log.solver`` and the written fields.

Per iteration (``Time``), from the log (:mod:`neofoam_tutorials.solver_log`):

* ``Ux_res``, ``Uy_res``, ``Uz_res``, ``p_res``, ``k_res``, ``epsilon_res`` -- the initial
  residuals; ``clock_s`` -- the ``ClockTime`` (whole seconds).

Of the whole run (every row):

* ``iterations`` -- the first iteration whose residuals all meet the tutorial's
  ``residualControl`` (:data:`TOLERANCE`), NaN if none does; ``wall_s`` the last
  ``ClockTime``, ``time_per_iteration_s`` = wall_s / iterations run;
* ``nCells``.

At the written iterations (forward filled), from ``U``:

* ``U_ped`` -- the pedestrian-level wind: the volume-weighted mean ``|U| / U_inlet`` of the
  cells below 5 m among the buildings (:data:`PEDESTRIAN`);
* ``U_wake`` -- the same in the wake behind them (:data:`WAKE`);
* ``profile_err`` -- the largest, over the stations, RMS of ``(|U| - |U|_OpenFOAM) / U_inlet``
  against OpenFOAM's profile on the same mesh (``reference/openfoam_profiles.csv``, rows of
  the same ``nCells``; NaN without).

A profile is ``|U|`` over the heights :data:`HEIGHTS` above a station (:data:`STATIONS`):
the value of the nearest cell (a snapped mesh has no straight cell columns to interpolate
along), NaN where that cell is farther than its own size (inside a building). The final
profiles are written to ``postProcessing/profiles.csv`` (``station, z, Umag``) for the plots.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from neofoam_tutorials import solver_log
from neofoam_tutorials.foam import PolyMesh, read_internal_field
from neofoam_tutorials.suite.workflow import time_directories

U_INLET = 10.0
#: the tutorial's residualControl (initial residuals)
TOLERANCE = {"Ux": 1e-4, "Uy": 1e-4, "Uz": 1e-4, "p": 1e-4, "k": 1e-4, "epsilon": 1e-4}
#: (min, max) corners of the averaging boxes [m]: the buildings span x 8-237, y 19-159
PEDESTRIAN = ((0.0, 0.0, 0.0), (250.0, 180.0, 5.0))
WAKE = ((240.0, 20.0, 0.0), (300.0, 160.0, 40.0))
#: profile stations (x, y) [m]: upstream, two streets, the wake
STATIONS = {
    "upstream": (-10.0, 90.0),
    "street_x90": (90.0, 90.0),
    "street_x150": (150.0, 70.0),
    "wake": (260.0, 90.0),
}
HEIGHTS = np.arange(2.0, 102.0, 2.0)
OPENFOAM_PROFILES = Path(__file__).with_name("reference") / "openfoam_profiles.csv"


def box_mean(centres: np.ndarray, volumes: np.ndarray, magnitude: np.ndarray, box) -> float:
    """The volume-weighted mean of ``magnitude`` over the cells whose centre is in ``box``."""
    inside = np.all((centres >= box[0]) & (centres <= box[1]), axis=1)
    return float((magnitude[inside] * volumes[inside]).sum() / volumes[inside].sum())


def nearest_cells(centres: np.ndarray, volumes: np.ndarray, x: float, y: float) -> np.ndarray:
    """Per height of :data:`HEIGHTS` above ``(x, y)`` the nearest cell, -1 inside a building."""
    size = np.cbrt(volumes)
    column = np.flatnonzero(np.hypot(centres[:, 0] - x, centres[:, 1] - y) < 2 * size.max())
    cells = []
    for z in HEIGHTS:
        distance = np.linalg.norm(centres[column] - (x, y, z), axis=1)
        nearest = column[np.argmin(distance)]
        cells.append(nearest if distance.min() <= size[nearest] else -1)
    return np.array(cells)


def profiles(stations: dict[str, np.ndarray], magnitude: np.ndarray) -> pd.DataFrame:
    """``|U|`` at the stations' heights (``station, z, Umag``), NaN inside a building."""
    frames = []
    for station, cells in stations.items():
        values = np.where(cells >= 0, magnitude[cells], np.nan)
        frames.append(pd.DataFrame({"station": station, "z": HEIGHTS, "Umag": values}))
    return pd.concat(frames, ignore_index=True)


def profile_error(table: pd.DataFrame, n_cells: int) -> float:
    if not OPENFOAM_PROFILES.is_file():
        return float("nan")
    stored = pd.read_csv(OPENFOAM_PROFILES)
    stored = stored[stored["nCells"] == n_cells]
    if stored.empty:
        return float("nan")
    errors = []
    for station in STATIONS:
        ours = table[table["station"] == station]["Umag"].to_numpy()
        theirs = stored[stored["station"] == station]["Umag"].to_numpy()
        errors.append(np.sqrt(np.nanmean((ours - theirs) ** 2)) / U_INLET)
    return float(max(errors))


def metrics(case: Path) -> pd.DataFrame:
    mesh = PolyMesh.read(case)
    centres, volumes, n = mesh.cell_centres, mesh.cell_volumes, mesh.n_cells
    stations = {name: nearest_cells(centres, volumes, *xy) for name, xy in STATIONS.items()}

    table = solver_log.residuals(case / "log.solver", list(TOLERANCE))
    table["iterations"] = solver_log.converged_at(table, TOLERANCE)
    table["wall_s"] = table["clock_s"].iloc[-1]
    table["time_per_iteration_s"] = table["wall_s"] / len(table)
    table["nCells"] = float(n)
    final = None
    for time in time_directories(case):
        if float(time.name) == 0 or not (time / "U").is_file():
            continue
        magnitude = np.linalg.norm(read_internal_field(time / "U", n), axis=1)
        final = profiles(stations, magnitude)
        row = table["Time"] == float(time.name)
        table.loc[row, "U_ped"] = box_mean(centres, volumes, magnitude, PEDESTRIAN) / U_INLET
        table.loc[row, "U_wake"] = box_mean(centres, volumes, magnitude, WAKE) / U_INLET
        table.loc[row, "profile_err"] = profile_error(final, n)
    if final is not None:
        (case / "postProcessing").mkdir(exist_ok=True)
        final.assign(nCells=n).to_csv(case / "postProcessing" / "profiles.csv", index=False)
    columns = ["U_ped", "U_wake", "profile_err"]
    table[columns] = table[columns].ffill()
    return table
