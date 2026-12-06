"""tankerBraking frames: the free surface in a glass tank showing its wetted wall (pvbatch)."""

import sys
from pathlib import Path
from typing import Any, Callable

from paraview import simple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _render  # noqa: E402

VIEW_SIZE = [1920, 1080]
BRAKING_ENDS = 2.2  # constant/frameAcceleration


def _scene(reader: Any, raytrace: bool) -> tuple[list[Any], Any, Callable[[float], str]]:
    """Free surface (alpha 0.5) and the tank wall coloured by alpha.water, from front left."""
    reader.MeshRegions = ["internalMesh", "patch/tank"]
    reader.CellArrays = ["alpha.water"]
    mesh = simple.ExtractBlock(registrationName="internalMesh", Input=reader)
    mesh.Selectors = ["/Root/internalMesh"]
    tank = simple.ExtractBlock(registrationName="tank", Input=reader)
    tank.Selectors = ["/Root/boundary/tank"]
    surface = simple.Contour(registrationName="free surface", Input=mesh)
    surface.ContourBy = ["POINTS", "alpha.water"]
    surface.Isosurfaces = [0.5]
    surface.ComputeNormals = 1
    rim = simple.FeatureEdges(registrationName="rim", Input=tank)
    rim.FeatureAngle = 60.0
    rim.BoundaryEdges = 0
    rim.NonManifoldEdges = 0
    rim.ManifoldEdges = 0

    view = _render.white_view(VIEW_SIZE, raytrace)
    # where the tank runs full there is no free surface: the wall shows the liquid
    shell = simple.Show(tank, view)
    simple.ColorBy(shell, ("POINTS", "alpha.water"))
    shell.Opacity = 0.35
    wetted = simple.GetColorTransferFunction("alpha.water")
    wetted.RGBPoints = [0.0, 0.88, 0.88, 0.90, 1.0, 0.30, 0.55, 0.95]
    wetted.AutomaticRescaleRangeMode = "Never"
    wetted.RescaleTransferFunction(0.0, 1.0)
    _render.plain(rim, view, [0.35, 0.35, 0.35]).LineWidth = 2.0
    water = _render.plain(surface, view, _render.WATER)
    water.Specular = 0.5
    water.SpecularPower = 40
    # driving direction +x: from the front left, slightly above
    view.CameraPosition = [9.0, -7.5, 4.0]
    view.CameraFocalPoint = [3.0, 0.0, -0.1]
    view.CameraViewUp = [0.0, 0.0, 1.0]
    view.CameraViewAngle = 30

    layout = simple.CreateLayout("tanker")
    layout.AssignView(0, view)
    layout.SetSize(*VIEW_SIZE)

    def text(time: float) -> str:
        state = "braking 0.5 g" if time <= BRAKING_ENDS else "stopped"
        return f"NeoFOAM  incompressibleVoFNeoN   tanker, {state}    t = {time:.2f} s"

    return [view], layout, text


_render.render(_scene)
