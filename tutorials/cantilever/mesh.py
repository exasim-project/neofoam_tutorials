"""The mesh of half a cantilever: cubes, with the load on the lowest row of the free end."""

from __future__ import annotations

from pathlib import Path

import gmsh
import numpy as np

#: the cantilever's length and height, and half its width [m]
SIZE = (2.0, 1.0, 0.5)


def cells(cells_up: int) -> tuple[int, int, int]:
    """The cubes along the length, the height and the half width."""
    along, up, deep = (round(cells_up * size / SIZE[1]) for size in SIZE)
    return along, up, deep


def write_mesh(path: Path, cells_up: int) -> np.ndarray:
    """Write the mesh with *cells_up* cubes over the height; the cubes' centres, in file order.

    Patches: ``wall`` (x = 0), ``symmetry`` (z = 0, the middle of the width) and ``load``.
    """
    along, up, deep = cells(cells_up)
    length, height, width = SIZE
    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        geo = gmsh.model.geo
        corners = [(0, 0), (length, 0), (length, height / up), (length, height), (0, height)]
        points = [geo.addPoint(x, y, 0) for x, y in corners]
        lines = [
            geo.addLine(start, end)
            for start, end in zip(points, points[1:] + points[:1], strict=True)
        ]
        for line, count in zip(lines, (along, 1, up - 1, along, up), strict=True):
            geo.mesh.setTransfiniteCurve(line, count + 1)
        side = geo.addPlaneSurface([geo.addCurveLoop(lines)])
        geo.mesh.setTransfiniteSurface(side, cornerTags=[points[i] for i in (0, 1, 3, 4)])
        geo.mesh.setRecombine(2, side)
        _, volume, _bottom, load, _end, _top, wall = geo.extrude(
            [(2, side)], 0, 0, width, numElements=[deep], recombine=True
        )
        geo.synchronize()
        for name, surface in {"wall": wall[1], "load": load[1], "symmetry": side}.items():
            gmsh.model.addPhysicalGroup(2, [surface], name=name)
        gmsh.model.addPhysicalGroup(3, [volume[1]], name="cantilever")
        gmsh.model.mesh.generate(3)
        gmsh.write(str(path))
        cube = gmsh.model.mesh.getElementType("hexahedron", 1)
        return gmsh.model.mesh.getBarycenters(cube, volume[1], False, True).reshape(-1, 3)
    finally:
        gmsh.finalize()
