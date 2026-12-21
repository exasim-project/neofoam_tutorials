"""The plots of the optimisation.

* ``history`` -- the compliance and the filled share at every solve;
* ``layout`` -- the surface of the best cantilever, both halves of it.
"""

from __future__ import annotations

from pathlib import Path

import h5py
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import vtk  # noqa: E402
from vtk.util.numpy_support import numpy_to_vtk  # noqa: E402

#: the surface of the part lies where the filtered density crosses this value
SURFACE = 0.5
#: the thickness of the drawn wall in cells
WALL = 3


def draw(folder: Path, history: pd.DataFrame, best: Path) -> None:
    out = folder / "plots"
    out.mkdir(exist_ok=True)
    figure = _history(history)
    figure.savefig(out / "history.png", dpi=130)
    plt.close(figure)
    _render(_filtered_density(best), out / "layout.png")


def _history(history: pd.DataFrame) -> plt.Figure:
    figure, (left, right) = plt.subplots(1, 2, figsize=(9, 3.6))
    solves = history.index + 1
    left.semilogy(solves, history["compliance"], color="C0")
    left.set(xlabel="solve", ylabel="compliance [-]")
    right.plot(solves, 100 * history["volume"], color="C1")
    right.set(xlabel="solve", ylabel="filled share [%]")
    for axes in (left, right):
        axes.grid(True, alpha=0.3)
    figure.tight_layout()
    return figure


def _filtered_density(case: Path) -> np.ndarray:
    """The density the solver used, indexed by z, y and x."""
    with h5py.File(case / "results/solid.vtkhdf") as file:
        data = file["VTKHDF"]
        # a parallel run writes a part per process, each with point numbers of its own
        starts = np.cumsum(data["NumberOfPoints"][:]) - data["NumberOfPoints"][:]
        entries = data["NumberOfConnectivityIds"][:]
        corners = data["Connectivity"][:] + np.repeat(starts, entries)
        centres = data["Points"][:][corners.reshape(-1, 8)].mean(axis=1).round(6)
        density = data["CellData/density"][: len(centres)]
    x, y, z = centres.T
    shape = [len(np.unique(axis)) for axis in (z, y, x)]
    return density[np.lexsort((x, y, z))].reshape(shape)


def _render(half: np.ndarray, path: Path) -> None:
    """The part's surface, seen from the free end."""
    whole = np.concatenate([half[::-1], half])
    whole = np.pad(whole, ((0, 0), (0, 0), (WALL, 0)), mode="edge")  # let the part enter the wall
    whole = np.pad(whole, 1)  # empty around, so the surface is closed
    image = vtk.vtkImageData()
    image.SetDimensions(*whole.shape[::-1])
    image.GetPointData().SetScalars(numpy_to_vtk(whole.ravel(), deep=True))
    surface = vtk.vtkFlyingEdges3D()
    surface.SetInputData(image)
    surface.SetValue(0, SURFACE)
    smooth = vtk.vtkWindowedSincPolyDataFilter()
    smooth.SetInputConnection(surface.GetOutputPort())
    smooth.SetNumberOfIterations(30)
    smooth.SetPassBand(0.05)
    normals = vtk.vtkPolyDataNormals()
    normals.SetInputConnection(smooth.GetOutputPort())
    normals.SetFeatureAngle(60)
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputConnection(normals.GetOutputPort())
    mapper.ScalarVisibilityOff()
    part = vtk.vtkActor()
    part.SetMapper(mapper)
    part.GetProperty().SetColor(0.45, 0.6, 0.75)
    part.GetProperty().SetSpecular(0.2)
    wall = vtk.vtkCubeSource()
    deep, up, _ = whole.shape
    wall.SetBounds(-0.5, WALL + 0.5, -0.1 * up, 1.1 * up, -0.1 * deep, 1.1 * deep)
    wall_mapper = vtk.vtkPolyDataMapper()
    wall_mapper.SetInputConnection(wall.GetOutputPort())
    wall_actor = vtk.vtkActor()
    wall_actor.SetMapper(wall_mapper)
    wall_actor.GetProperty().SetColor(0.75, 0.75, 0.75)
    renderer = vtk.vtkRenderer()
    renderer.SetBackground(1, 1, 1)
    renderer.AddActor(part)
    renderer.AddActor(wall_actor)
    camera = renderer.GetActiveCamera()
    camera.SetPosition(1.3, 0.6, 1.4)
    camera.SetFocalPoint(0, 0, 0)
    camera.SetViewUp(0, 1, 0)
    renderer.ResetCamera()
    camera.Zoom(1.4)
    window = vtk.vtkRenderWindow()
    window.SetOffScreenRendering(1)
    window.SetMultiSamples(8)
    window.SetSize(1200, 800)
    window.AddRenderer(renderer)
    window.Render()
    grab = vtk.vtkWindowToImageFilter()
    grab.SetInput(window)
    writer = vtk.vtkPNGWriter()
    writer.SetFileName(str(path))
    writer.SetInputConnection(grab.GetOutputPort())
    writer.Write()
