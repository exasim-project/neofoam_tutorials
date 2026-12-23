"""The plots of the optimisation.

* ``history`` -- the compliance and the filled share at every solve;
* ``layout`` -- the best beam, both halves of it.
"""

from __future__ import annotations

from pathlib import Path

import h5py
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402


def draw(folder: Path, history: pd.DataFrame, best: Path, reference: float) -> None:
    out = folder / "plots"
    out.mkdir(exist_ok=True)
    figures = {"history": _history(history, reference), "layout": _layout(best)}
    for name, figure in figures.items():
        figure.savefig(out / f"{name}.png", dpi=130)
        plt.close(figure)


def _history(history: pd.DataFrame, reference: float) -> plt.Figure:
    figure, (left, right) = plt.subplots(1, 2, figsize=(9, 3.6))
    solves = history.index + 1
    left.semilogy(solves, history["compliance"], color="C0", label="GEMSEO and neofoam_fem")
    left.axhline(reference, color="k", ls="--", lw=1, label="reference program")
    left.set(xlabel="solve", ylabel="compliance [-]")
    left.legend(fontsize="small")
    right.plot(solves, 100 * history["volume"], color="C1")
    right.set(xlabel="solve", ylabel="filled share [%]")
    for axes in (left, right):
        axes.grid(True, alpha=0.3)
    figure.tight_layout()
    return figure


def _layout(case: Path) -> plt.Figure:
    half = _filtered_density(case)
    figure, axes = plt.subplots(figsize=(9, 2.2), layout="constrained")
    whole = np.hstack([half[:, ::-1], half])
    length = whole.shape[1] / whole.shape[0]
    extent = (-length / 2, length / 2, 0.0, 1.0)
    drawn = axes.imshow(whole, cmap="gray_r", vmin=0, vmax=1, origin="lower", extent=extent)
    axes.set(xlabel="x [m]", ylabel="y [m]")
    figure.colorbar(drawn, ax=axes, label="density [-]")
    return figure


def _filtered_density(case: Path) -> np.ndarray:
    """The density the solver used, rows from the bottom."""
    with h5py.File(case / "results/solid.vtkhdf") as file:
        data = file["VTKHDF"]
        corners = data["Points"][:][data["Connectivity"][:].reshape(-1, 4)]
        density = data["CellData/density"][:]
    x, y = corners[:, :, :2].mean(axis=1).round(9).T
    return density[np.lexsort((x, y))].reshape(len(np.unique(y)), -1)
