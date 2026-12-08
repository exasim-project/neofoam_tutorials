"""windAroundBuildings' plots: the wind profiles and speeds against OpenFOAM, run time.

* ``profiles`` -- |U| / U_inlet over the height at the four stations per mesh (the first
  executor; the others agree), from collect's profiles.csv, with OpenFOAM's on the same
  mesh dashed (reference/openfoam_profiles.csv);
* ``wind_speed`` -- the pedestrian-level and the wake wind speed per mesh and executor,
  with OpenFOAM's;
* ``residuals`` -- the initial residuals of Ux and p over the iterations per case (collect's
  histories.csv), the tutorial's tolerance dotted;
* ``wall_time`` -- the wall time of the 400 iterations per mesh and executor.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from neofoam_tutorials.suite.plots import MARKERS, histories, history_plot, profiles, save

BY = ["mesh", "executor"]
STATIONS = ("upstream", "street_x90", "street_x150", "wake")
U_INLET = 10.0


def profiles_plot(results: pd.DataFrame, openfoam: pd.DataFrame) -> plt.Figure:
    fig, axes = plt.subplots(1, len(STATIONS), figsize=(12, 4.5), sharey=True)
    first = results[results["executor"] == results["executor"].iloc[0]]
    computed = profiles()
    for row in first.itertuples(index=False):
        profile = computed[computed["case"] == row.case]
        stored = openfoam[openfoam["nCells"] == profile["nCells"].iloc[0]]
        for ax, station in zip(axes, STATIONS):
            ours = profile[profile["station"] == station]
            (line,) = ax.plot(ours["Umag"] / U_INLET, ours["z"], label=f"{row.case}")
            theirs = stored[stored["station"] == station]
            ax.plot(
                theirs["Umag"] / U_INLET,
                theirs["z"],
                "--",
                color=line.get_color(),
                alpha=0.8,
                label=f"OpenFOAM {row.mesh}",
            )
    for ax, station in zip(axes, STATIONS):
        ax.set(title=station, xlabel="|U| / U_inlet [-]")
        ax.grid(True, alpha=0.3)
    axes[0].set_ylabel("height z [m]")
    axes[-1].legend(fontsize="small")
    fig.tight_layout()
    return fig


def wind_speed_plot(results: pd.DataFrame, openfoam: pd.DataFrame) -> plt.Figure:
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5))
    meshes = list(dict.fromkeys(results["mesh"]))
    stored = openfoam.set_index("mesh").reindex(meshes)
    for ax, column, title in zip(axes, ("U_ped", "U_wake"), ("pedestrian level", "wake")):
        for i, (executor, rows) in enumerate(results.groupby("executor")):
            x = [meshes.index(m) + 0.1 * (i - 1) for m in rows["mesh"]]
            ax.plot(x, rows[column], MARKERS[i], markerfacecolor="none", label=executor)
        ax.plot(range(len(meshes)), stored[column], "k_", markersize=20, label="OpenFOAM")
        ax.set_xticks(range(len(meshes)), meshes)
        ax.set(xlabel="mesh", ylabel="mean |U| / U_inlet [-]", title=title)
        ax.grid(True, alpha=0.3)
    axes[-1].legend(fontsize="small")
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


def plot(results: pd.DataFrame, references: dict[str, pd.DataFrame], out: Path) -> None:
    save(profiles_plot(results, references["openfoam_profiles"]), out / "profiles")
    save(wind_speed_plot(results, references["openfoam"]), out / "wind_speed")
    history = histories()
    fig = history_plot(history, "Ux_res", "initial residual", BY)
    ax = fig.axes[0]
    for i, (_, rows) in enumerate(history.sort_values("Time").groupby(BY)):
        ax.plot(rows["Time"], rows["p_res"], color=ax.lines[i].get_color(), linestyle="--")
    ax.axhline(1e-4, color="grey", linestyle=":")
    for line in ax.lines:
        line.set_marker("")
    ax.set(xlabel="SIMPLE iteration", title="Ux (solid) and p (dashed)")
    ax.legend(ax.lines[: len(ax.lines) // 2], [" ".join(k) for k, _ in history.groupby(BY)])
    save(fig, out / "residuals")
    save(wall_time_plot(results), out / "wall_time")
