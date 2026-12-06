"""damBreakWithObstacle frames: side and top view of the translucent free surface (pvbatch)."""

import sys
from pathlib import Path
from typing import Any, Callable

from paraview import simple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import _render  # noqa: E402

OBSTACLE = [0.85, 0.85, 0.87]
# each view 1060 x 1140, side by side; even sizes for h264
VIEW_SIZE = [1060, 1140]


def _scene(reader: Any, raytrace: bool) -> tuple[list[Any], Any, Callable[[float], str]]:
    """Free surface (alpha 0.5), obstacle and tank outline in a side and a top view."""
    reader.MeshRegions = ["internalMesh", "patch/walls"]
    reader.CellArrays = ["alpha.water", "U"]
    mesh = simple.ExtractBlock(registrationName="internalMesh", Input=reader)
    mesh.Selectors = ["/Root/internalMesh"]
    walls = simple.ExtractBlock(registrationName="walls", Input=reader)
    walls.Selectors = ["/Root/boundary/walls"]
    # the obstacle is the part of the walls patch inside this box (subsetMesh's hole)
    obstacle = simple.Clip(registrationName="obstacle", Input=walls)
    obstacle.ClipType = "Box"
    obstacle.ClipType.Position = [0.37, 0.37, -0.01]
    obstacle.ClipType.Length = [0.26, 0.26, 0.27]
    obstacle.Invert = 1
    outline = simple.Outline(registrationName="outline", Input=mesh)
    surface = simple.Contour(registrationName="free surface", Input=mesh)
    surface.ContourBy = ["POINTS", "alpha.water"]
    surface.Isosurfaces = [0.5]
    surface.ComputeNormals = 1

    side = _render.white_view(VIEW_SIZE, raytrace)
    top = _render.white_view(VIEW_SIZE, raytrace)
    for view in (side, top):
        _render.plain(outline, view, _render.INK).LineWidth = 2.0
        _render.plain(obstacle, view, OBSTACLE)
        _render.plain(surface, view, _render.WATER, opacity=0.35)
    side.CameraPosition = [0.5, 3.85, 0.54]
    side.CameraFocalPoint = [0.5, 0.5, 0.5]
    side.CameraViewUp = [0.0, 0.0, 1.0]
    top.CameraPosition = [0.5, 0.5, 4.07]
    top.CameraFocalPoint = [0.5, 0.5, 0.5]
    top.CameraViewUp = [0.0, -1.0, 0.0]

    layout = simple.CreateLayout("side and top")
    layout.SplitHorizontal(0, 0.5)
    layout.AssignView(1, side)
    layout.AssignView(2, top)
    # pvbatch has no window: without a layout size the screenshot tiles the views
    layout.SetSize(2 * VIEW_SIZE[0], VIEW_SIZE[1])

    def text(time: float) -> str:
        return f"NeoFOAM  incompressibleVoFNeoN   damBreakWithObstacle    t = {time:.2f} s"

    return [side, top], layout, text


_render.render(_scene)
