"""The mesh of half an MBB beam: square cells, the load and the roller on an edge of one cell."""

from __future__ import annotations

from pathlib import Path

import gmsh
import numpy as np

#: the size of half the beam [m]
LENGTH, HEIGHT = 3.0, 1.0


def write_mesh(path: Path, cells_up: int) -> np.ndarray:
    """Write the mesh with *cells_up* cells over the height; the cells' centres, in file order.

    Patches: ``symmetry`` (the middle of the beam), ``load`` and ``roller``.
    """
    cells_along = round(cells_up * LENGTH / HEIGHT)
    cell = HEIGHT / cells_up
    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        geo = gmsh.model.geo
        corners = [(0, 0), (LENGTH - cell, 0), (LENGTH, 0), (LENGTH, HEIGHT), (cell, HEIGHT)]
        points = [geo.addPoint(x, y, 0) for x, y in [*corners, (0, HEIGHT)]]
        bottom, roller, right, top, load, symmetry = lines = [
            geo.addLine(start, end)
            for start, end in zip(points, points[1:] + points[:1], strict=True)
        ]
        beam = geo.addPlaneSurface([geo.addCurveLoop(lines)])
        for line in (bottom, top):
            geo.mesh.setTransfiniteCurve(line, cells_along)
        for line in (roller, load):
            geo.mesh.setTransfiniteCurve(line, 2)
        for line in (right, symmetry):
            geo.mesh.setTransfiniteCurve(line, cells_up + 1)
        geo.mesh.setTransfiniteSurface(beam, cornerTags=[points[i] for i in (0, 2, 3, 5)])
        geo.mesh.setRecombine(2, beam)
        geo.synchronize()
        for name, line in {"symmetry": symmetry, "load": load, "roller": roller}.items():
            gmsh.model.addPhysicalGroup(1, [line], name=name)
        gmsh.model.addPhysicalGroup(2, [beam], name="beam")
        gmsh.model.mesh.generate(2)
        gmsh.write(str(path))
        quadrangle = gmsh.model.mesh.getElementType("quadrangle", 1)
        centres = gmsh.model.mesh.getBarycenters(quadrangle, beam, False, True)
        return centres.reshape(-1, 3)[:, :2]
    finally:
        gmsh.finalize()
