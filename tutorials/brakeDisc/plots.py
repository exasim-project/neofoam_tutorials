"""The plots of the study.

* ``curve`` -- the lightest disc for each temperature limit, and the start disc;
* ``ranking`` -- which dimension, and which uncertain condition, matters for what;
* ``stops`` -- the start and the best disc over the ten stops;
* ``safety`` -- the best disc under 10,000 random conditions;
* ``discs`` -- temperature and stress in both at the end of the tenth stop.
"""

from __future__ import annotations

import subprocess
from collections.abc import Mapping
from pathlib import Path

import h5py
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import vtk  # noqa: E402
from brake import Brake, brake_disc, table  # noqa: E402
from neofoam.tooling.casebuild import patch  # noqa: E402
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray  # noqa: E402

BEST, START, INK, OVER = "#257de0", "#f47230", "#666666", "#ec4647"
LABELS = {
    "mass": "mass [kg]",
    "temperature": "hottest point [°C]",
    "stress": "pad face stress [MPa]",
    "hat_stress": "hat stress [MPa]",
    "tilt": "bending [µm]",
}
INPUTS = {
    "t_ring": "ring thickness",
    "gap": "gap",
    "t_vane": "vane thickness",
    "t_hat": "hat wall",
    "h_hat": "hat height",
    "cooling": "cooling",
    "heat": "heat of a stop",
    "conductivity": "conductivity",
    "stiffness": "stiffness",
    "expansion": "expansion",
    "ring_error": "casting error",
    "wear": "wear",
}
#: the end of the tenth stop [s]
HOTTEST = 544.0


def draw(
    folder: Path,
    start: pd.Series,
    curve: pd.DataFrame,
    best: pd.Series,
    ranks: tuple[pd.DataFrame, pd.DataFrame],
    cases: pd.DataFrame,
    safety: pd.DataFrame,
) -> None:
    out = folder / "plots"
    out.mkdir(exist_ok=True)
    discs = {"start": start, "best": best}
    solved = {name: _solve_to_hottest(folder / f"hottest/{name}", d) for name, d in discs.items()}
    figures = {
        "curve": _curve(curve, start, best),
        "ranking": _ranking(*ranks),
        "stops": _stops(solved),
        "safety": _safety(cases, safety),
    }
    for name, figure in figures.items():
        figure.savefig(out / f"{name}.png", dpi=130)
        plt.close(figure)
    _render(solved, out / "discs.png")


def _solve_to_hottest(case: Path, disc: Mapping[str, float]) -> Path:
    """The case of *disc*, solved to the end of the tenth stop, which it writes."""
    if not (case / "results/solid.vtkhdf").exists():
        inputs = {name: disc[name] for name in Brake.model_fields if name in disc}
        times = patch("system/controlDict.yaml", {"endTime": HOTTEST, "writeInterval": HOTTEST})
        (brake_disc(Brake(**inputs)) | times).build_at(case)
        with (case / "log").open("w") as log:
            command = ["neofoam", "solver", "thermoelasticsolid"]
            subprocess.run(command, cwd=case, check=True, stdout=log, stderr=log)
    return case


def _curve(curve: pd.DataFrame, start: pd.Series, best: pd.Series) -> plt.Figure:
    figure, ax = plt.subplots(figsize=(7, 4.2), layout="constrained")
    ax.plot(curve["temperature"], curve["mass"], "o-", color=BEST, lw=2, ms=7)
    ax.plot(start["temperature"], start["mass"], "D", color=START, ms=9)
    ax.annotate(
        f"start disc, {start['mass']:.2f} kg",
        (start["temperature"], start["mass"]),
        xytext=(10, 0),
        textcoords="offset points",
        va="center",
    )
    ax.annotate(
        f"as hot, {best['mass']:.2f} kg ({best['mass'] / start['mass'] - 1:+.0%})",
        (best["temperature"], best["mass"]),
        xytext=(10, 8),
        textcoords="offset points",
    )
    ax.set(xlabel=LABELS["temperature"], ylabel=LABELS["mass"])
    _quiet(ax)
    return figure


def _ranking(dimensions: pd.DataFrame, conditions: pd.DataFrame) -> plt.Figure:
    figure, axes = plt.subplots(1, 2, figsize=(11, 4.4), layout="constrained")
    titles = ("the designer's dimensions", "the uncertain conditions")
    for ax, ranks, title in zip(axes, (dimensions, conditions), titles, strict=True):
        share = 100 * ranks[list(LABELS)].clip(0, 1)
        ax.imshow(share, cmap="Blues", vmin=0, vmax=100, aspect="auto")
        for (row, column), value in np.ndenumerate(share.to_numpy()):
            ink = "white" if value > 55 else "#191919"
            ax.text(column, row, f"{value:.0f}", ha="center", va="center", color=ink)
        names = [label.split(" [")[0].replace(" ", "\n", 1) for label in LABELS.values()]
        ax.set_xticks(range(len(LABELS)), names)
        ax.set_yticks(range(len(share)), [INPUTS[name] for name in share.index])
        ax.set_title(title)
        ax.tick_params(length=0)
        ax.spines[:].set_visible(False)
    figure.suptitle("share of the variance that goes away if this input is known [%]")
    return figure


def _stops(solved: Mapping[str, Path]) -> plt.Figure:
    figure, axes = plt.subplots(3, 1, figsize=(9, 7), sharex=True, layout="constrained")
    for name, colour in (("start", START), ("best", BEST)):
        case = solved[name]
        values = {
            "temperature": table(case, "pad_temperature") - 273.15,
            "hat_stress": table(case, "hat_stress") / 1e6,
            "tilt": (table(case, "pad_outer") - table(case, "pad_inner")) * 1e6,
        }
        for ax, (quantity, series) in zip(axes, values.items(), strict=True):
            ax.plot(series.index / 60, series, color=colour, lw=2, label=f"{name} disc")
            ax.set_ylabel(LABELS[quantity])
    for ax in axes:
        _quiet(ax)
    axes[0].legend(frameon=False, loc="upper left")
    axes[-1].set_xlabel("time [min]")
    return figure


def _safety(cases: pd.DataFrame, safety: pd.DataFrame) -> plt.Figure:
    figure, axes = plt.subplots(2, 2, figsize=(9, 6), layout="constrained")
    for ax, (name, row) in zip(axes.flat, safety.iterrows(), strict=True):
        _, edges, bars = ax.hist(cases[name], bins=50, color=BEST, rwidth=0.9)
        for left, bar in zip(edges, bars, strict=False):
            if left >= row["limit"]:
                bar.set_color(OVER)
        ax.axvline(row["limit"], color="#191919", lw=1.5)
        ax.set_title(f"{row['over']:.0%} over the limit of {row['limit']:.0f}", fontsize=11)
        ax.set_xlabel(LABELS[str(name)])
        ax.set_yticks([])
        _quiet(ax)
        ax.grid(False)
    return figure


def _quiet(ax: plt.Axes) -> None:
    ax.grid(True, alpha=0.25)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_axisbelow(True)


def _render(solved: Mapping[str, Path], path: Path) -> None:
    """Both discs with an open quarter: temperature on the left, stress on the right."""
    parts = {name: _quarter(case) for name, case in solved.items()}
    hottest = max(part["T"].max() for part in parts.values())
    window = vtk.vtkRenderWindow()
    window.SetOffScreenRendering(1)
    window.SetMultiSamples(8)
    window.SetSize(1600, 1200)
    for row, (name, part) in enumerate(parts.items()):
        bar = row == 1
        low = 0.5 * (1 - row)
        left, right = (0.0, low, 0.5, low + 0.5), (0.5, low, 1.0, low + 0.5)
        heat = f"{name} disc: temperature [°C]"
        stress = f"{name} disc: von Mises stress [MPa]"
        window.AddRenderer(_view(part, "T", heat, hottest, "inferno", left, bar))
        window.AddRenderer(_view(part, "stress", stress, 150.0, "viridis", right, bar))
    window.Render()
    grab = vtk.vtkWindowToImageFilter()
    grab.SetInput(window)
    writer = vtk.vtkPNGWriter()
    writer.SetFileName(str(path))
    writer.SetInputConnection(grab.GetOutputPort())
    writer.Write()


def _quarter(case: Path) -> dict[str, np.ndarray]:
    with h5py.File(case / "results/solid.vtkhdf") as file:
        data = file["VTKHDF"]
        points, cells = data["NumberOfPoints"][-1], data["NumberOfCells"][-1]
        corners = data["Connectivity"][-data["NumberOfConnectivityIds"][-1] :]
        return {
            "points": data["Points"][-points:],
            "cells": corners.reshape(cells, -1)[:, :4].astype(np.int64),
            "T": data["PointData/T"][-points:] - 273.15,
            "stress": data["CellData/von_mises"][-cells:] / 1e6,
        }


def _view(
    part: Mapping[str, np.ndarray],
    field: str,
    title: str,
    highest: float,
    colours: str,
    place: tuple[float, float, float, float],
    bar: bool,
) -> vtk.vtkRenderer:
    whole = vtk.vtkAppendFilter()
    of_cells = len(part[field]) == len(part["cells"])
    for quarter in range(3):  # the fourth stays open and shows the section
        grid = vtk.vtkUnstructuredGrid()
        points, cells = vtk.vtkPoints(), vtk.vtkCellArray()
        turn = quarter * np.pi / 2
        x, y, z = part["points"].T
        turned = np.column_stack(
            [x * np.cos(turn) - y * np.sin(turn), x * np.sin(turn) + y * np.cos(turn), z]
        )
        points.SetData(numpy_to_vtk(turned, deep=1))
        offsets = np.arange(0, 4 * len(part["cells"]) + 1, 4, dtype=np.int64)
        corners = part["cells"].ravel()
        cells.SetData(
            numpy_to_vtkIdTypeArray(offsets, deep=1), numpy_to_vtkIdTypeArray(corners, deep=1)
        )
        grid.SetPoints(points)
        grid.SetCells(vtk.VTK_TETRA, cells)
        values = numpy_to_vtk(part[field], deep=1)
        values.SetName(field)
        (grid.GetCellData() if of_cells else grid.GetPointData()).AddArray(values)
        whole.AddInputData(grid)
    source = whole
    if of_cells:
        source = vtk.vtkCellDataToPointData()
        source.SetInputConnection(whole.GetOutputPort())
    skin = vtk.vtkDataSetSurfaceFilter()
    skin.SetInputConnection(source.GetOutputPort())
    normals = vtk.vtkPolyDataNormals()
    normals.SetInputConnection(skin.GetOutputPort())
    normals.SetFeatureAngle(30)
    lowest = 20.0 if field == "T" else 0.0
    scale = vtk.vtkColorTransferFunction()
    for step in np.linspace(0, 1, 33):
        scale.AddRGBPoint(
            lowest + step * (highest - lowest), *matplotlib.colormaps[colours](step)[:3]
        )
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputConnection(normals.GetOutputPort())
    mapper.SetScalarModeToUsePointFieldData()
    mapper.SelectColorArray(field)
    mapper.SetLookupTable(scale)
    actor = vtk.vtkActor()
    actor.SetMapper(mapper)
    renderer = vtk.vtkRenderer()
    renderer.SetBackground(1, 1, 1)
    renderer.SetViewport(*place)
    renderer.AddActor(actor)
    caption = vtk.vtkTextActor()
    caption.SetInput(title)
    caption.GetTextProperty().SetColor(0.1, 0.1, 0.1)
    caption.GetTextProperty().SetFontSize(26)
    caption.SetPosition(30, 555)
    renderer.AddViewProp(caption)
    if bar:
        legend = vtk.vtkScalarBarActor()
        legend.SetLookupTable(scale)
        legend.SetNumberOfLabels(5)
        legend.SetOrientationToHorizontal()
        legend.SetWidth(0.6)
        legend.SetHeight(0.08)
        legend.SetPosition(0.2, 0.01)
        legend.SetLabelFormat("{:.0f}")
        legend.UnconstrainedFontSizeOn()
        text = legend.GetLabelTextProperty()
        text.SetColor(0.1, 0.1, 0.1)
        text.SetFontSize(22)
        text.ShadowOff()
        text.ItalicOff()
        text.BoldOff()
        renderer.AddViewProp(legend)
    camera = renderer.GetActiveCamera()
    camera.SetPosition(0.9, -1.1, 0.95)
    camera.SetViewUp(0, 0, 1)
    renderer.ResetCamera()
    camera.Zoom(1.3)
    return renderer
