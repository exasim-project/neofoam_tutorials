"""The mesh of a quarter plate with an elliptical hole, for half axes in mm."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from math import sqrt
from pathlib import Path

import gmsh
import numpy as np

#: half the side of the plate [mm], 20 times the radius of the starting hole
HALF_SIDE = 200.0
#: cells along the quarter hole (even), and from the hole to the plate's edge
AROUND, OUTWARD = 64, 56
#: each cell is this much longer than its neighbour towards the hole
GROWTH = 1.1


def write_mesh(path: Path, width: float, height: float) -> None:
    """Write a structured mesh in metres, fine at the hole of half axes *width* and *height*.

    The same cells are stretched for every hole, so a node moves smoothly with the shape.
    """
    with _mesh(width, height):
        gmsh.write(str(path))


def node_movement(width: float, height: float) -> tuple[np.ndarray, np.ndarray]:
    """How far each node of the mesh moves per mm of *width*, and of *height* [m/mm]."""
    step = 1e-4
    by_width = _nodes(width + step, height) - _nodes(width - step, height)
    by_height = _nodes(width, height + step) - _nodes(width, height - step)
    return by_width / (2 * step), by_height / (2 * step)


def _nodes(width: float, height: float) -> np.ndarray:
    """The x and y of every node [m], in the order of the mesh file."""
    with _mesh(width, height):
        tags, coordinates, _ = gmsh.model.mesh.getNodes()
    return 1e-3 * coordinates.reshape(-1, 3)[np.argsort(tags), :2]


@contextmanager
def _mesh(width: float, height: float) -> Iterator[None]:
    """The mesh as gmsh's current model, in mm."""
    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.option.setNumber("Mesh.ScalingFactor", 1e-3)  # of the written file
        _draw(width, height)
        gmsh.model.mesh.generate(2)
        gmsh.model.mesh.setOrder(2)
        yield
    finally:
        gmsh.finalize()


def _draw(width: float, height: float) -> None:
    geo, side = gmsh.model.geo, HALF_SIDE
    centre, on_x, on_y = (geo.addPoint(x, y, 0) for x, y in [(0, 0), (width, 0), (0, height)])
    middle = geo.addPoint(width / sqrt(2), height / sqrt(2), 0)
    edge_x, corner, edge_y = (
        geo.addPoint(x, y, 0) for x, y in [(side, 0), (side, side), (0, side)]
    )
    longest = on_x if width >= height else on_y
    hole = [
        geo.addEllipseArc(on_x, centre, longest, middle),
        geo.addEllipseArc(middle, centre, longest, on_y),
    ]
    right, top = geo.addLine(edge_x, corner), geo.addLine(corner, edge_y)
    cut_x, diagonal, cut_y = (
        geo.addLine(start, end) for start, end in [(on_x, edge_x), (middle, corner), (on_y, edge_y)]
    )
    plate = [
        geo.addPlaneSurface([geo.addCurveLoop([cut_x, right, -diagonal, -hole[0]])]),
        geo.addPlaneSurface([geo.addCurveLoop([diagonal, top, -cut_y, -hole[1]])]),
    ]
    for curve in (*hole, right, top):
        geo.mesh.setTransfiniteCurve(curve, AROUND // 2 + 1)
    for curve in (cut_x, diagonal, cut_y):
        geo.mesh.setTransfiniteCurve(curve, OUTWARD + 1, "Progression", GROWTH)
    for surface in plate:
        geo.mesh.setTransfiniteSurface(surface)
    geo.synchronize()
    patches = {"right": [right], "top": [top], "cut_x": [cut_x], "cut_y": [cut_y], "hole": hole}
    for name, curves in patches.items():
        gmsh.model.addPhysicalGroup(1, curves, name=name)
    gmsh.model.addPhysicalGroup(2, plate, name="plate")
