"""motorBike's plots: the force coefficients against OpenFOAM, their history, run time.

* ``coefficients`` -- Cd and Cl per mesh and executor, with OpenFOAM's on the same mesh
  (reference/openfoam.csv);
* ``history`` -- Cd and Cl at the written iterations per case (collect's histories.csv);
* ``residuals`` -- the initial residuals of Ux and p over the iterations per case;
* ``wall_time`` -- the wall time of the 500 iterations per mesh and executor.
"""

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from neofoam_tutorials.suite.plots import MARKERS, histories, history_plot, save

BY = ["mesh", "executor"]
#: controlDict's writeInterval: metrics.py forward-fills Cd and Cl between the writes
WRITE_INTERVAL = 100


def coefficients_plot(results: pd.DataFrame, openfoam: pd.DataFrame) -> plt.Figure:
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5))
    meshes = list(dict.fromkeys(results["mesh"]))
    stored = openfoam.set_index("mesh").reindex(meshes)
    for ax, column, label in zip(axes, ("Cd", "Cl"), ("drag", "lift")):
        for i, (executor, rows) in enumerate(results.groupby("executor")):
            x = [meshes.index(m) + 0.1 * (i - 1) for m in rows["mesh"]]
            ax.plot(x, rows[column], MARKERS[i], markerfacecolor="none", label=executor)
        ax.plot(range(len(meshes)), stored[column], "k_", markersize=20, label="OpenFOAM")
        ax.set_xticks(range(len(meshes)), meshes)
        ax.set(xlabel="mesh", ylabel=f"{column} [-]", title=f"{label} coefficient")
        ax.grid(True, alpha=0.3)
    axes[-1].legend(fontsize="small")
    fig.tight_layout()
    return fig


def history_plot_at_writes(history: pd.DataFrame) -> plt.Figure:
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5))
    written = history[history["Time"] % WRITE_INTERVAL == 0].sort_values("Time")
    for ax, column in zip(axes, ("Cd", "Cl")):
        for key, rows in written.groupby(BY):
            ax.plot(rows["Time"], rows[column], marker="o", label=" ".join(key))
        ax.set(xlabel="SIMPLE iteration", ylabel=f"{column} [-]", title=f"{column} at the writes")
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
    save(coefficients_plot(results, references["openfoam"]), out / "coefficients")
    history = histories()
    save(history_plot_at_writes(history), out / "history")
    fig = history_plot(history, "Ux_res", "initial residual", BY)
    ax = fig.axes[0]
    for i, (_, rows) in enumerate(history.sort_values("Time").groupby(BY)):
        ax.plot(rows["Time"], rows["p_res"], color=ax.lines[i].get_color(), linestyle="--")
    for line in ax.lines:
        line.set_marker("")
    ax.set(xlabel="SIMPLE iteration", title="Ux (solid) and p (dashed)")
    ax.legend(ax.lines[: len(ax.lines) // 2], [" ".join(k) for k, _ in history.groupby(BY)])
    save(fig, out / "residuals")
    save(wall_time_plot(results), out / "wall_time")
