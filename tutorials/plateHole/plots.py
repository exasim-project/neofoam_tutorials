"""The plots of the optimisation.

* ``history`` -- the peak stress and the half axes at every point GEMSEO tried;
* ``stress`` -- the von Mises stress around the first and the best hole.
"""

from __future__ import annotations

import json
from pathlib import Path

import h5py
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

#: the part of the plate that ``stress`` shows [mm]
SHOWN = 30.0


def draw(folder: Path, history: pd.DataFrame, table: dict[str, dict[str, float]]) -> None:
    out = folder / "plots"
    out.mkdir(exist_ok=True)
    cases = [_case(folder / "runs", table[name]) for name in ("start", "optimum")]
    figures = {"history": _history(history, table["exact"]), "stress": _stress(cases, table)}
    for name, figure in figures.items():
        figure.savefig(out / f"{name}.png", dpi=130)
        plt.close(figure)


def _case(runs: Path, hole: dict[str, float]) -> Path:
    """The solved case of *hole*."""

    def distance(folder: Path) -> float:
        inputs = json.loads((folder / "inputs.json").read_text())
        return sum((inputs[name] - hole[name]) ** 2 for name in inputs)

    return min(runs.iterdir(), key=distance) / "case"


def _history(history: pd.DataFrame, exact: dict[str, float]) -> plt.Figure:
    figure, (left, right) = plt.subplots(1, 2, figsize=(9, 3.6))
    points = history.index + 1
    left.plot(points, history["peak_stress"], "o-", color="C0")
    left.axhline(exact["peak_stress"], color="k", ls="--", lw=1, label="exact optimum")
    left.set(xlabel="solve", ylabel="peak stress [MPa]")
    for name, colour in (("width", "C0"), ("height", "C1")):
        right.plot(points, history[name], "o-", color=colour, label=f"half {name}")
        right.axhline(exact[name], color=colour, ls="--", lw=1)
    right.set(xlabel="solve", ylabel="half axis [mm]")
    for axes in (left, right):
        axes.grid(True, alpha=0.3)
        axes.legend(fontsize="small")
    figure.tight_layout()
    return figure


def _stress(cases: list[Path], table: dict[str, dict[str, float]]) -> plt.Figure:
    figure, axes = plt.subplots(1, 2, figsize=(9, 4.2), sharey=True, layout="constrained")
    colours = {"vmin": 0.0, "vmax": table["start"]["peak_stress"], "cmap": "viridis"}
    for ax, case, name in zip(axes, cases, ("start", "optimum"), strict=True):
        with h5py.File(case / "results/solid.vtkhdf") as file:
            data = file["VTKHDF"]
            points = 1e3 * data["Points"][:]
            triangles = data["Connectivity"][:].reshape(-1, 3)
            stress = data["CellData/von_mises"][:] / 1e6
        drawn = ax.tripcolor(points[:, 0], points[:, 1], triangles, stress, **colours)
        hole = table[name]
        title = f"{name}: {hole['width']:.1f} x {hole['height']:.1f} mm"
        ax.set(title=f"{title}, peak {hole['peak_stress']:.0f} MPa", xlabel="x [mm]")
        ax.set(xlim=(0, SHOWN), ylim=(0, SHOWN), aspect="equal")
    axes[0].set_ylabel("y [mm]")
    figure.colorbar(drawn, ax=axes, label="von Mises stress [MPa]")
    return figure
