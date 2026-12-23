"""The brake disc: from its dimensions to a mesh, with FreeCAD and gmsh."""

from __future__ import annotations

import math
import os
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path

import gmsh
import numpy as np
from neofoam_fem.mesh.solid_mesh import step_to_msh

HERE = Path(__file__).resolve().parent
#: an environment with FreeCAD
FREECAD_ENV = Path(
    os.environ.get("FREECAD_ENV", "~/projects/AgenticEngineering/.pixi/envs/default")
).expanduser()
#: the hat's outer and the rings' outer radius, the lower ring's inner radius [mm]
HAT, OUTER, INNER = 64.0, 120.0, 60.0
CORNER = 3.0
#: cells around a full circle of a rounded corner, where the hat's stress peaks
CELLS_PER_CIRCLE = 20


@dataclass(frozen=True)
class Disc:
    """The dimensions of disc.FCStd [mm]."""

    t_ring: float = 7.0
    gap: float = 10.0
    t_vane: float = 6.0
    t_hat: float = 7.0
    h_hat: float = 24.0
    wear: float = 0.0

    @property
    def pad_top(self) -> float:
        """The height of the upper pad face."""
        return 2 * self.t_ring + self.gap - self.wear

    @property
    def hat_top(self) -> float:
        return 2 * self.t_ring + self.gap + self.h_hat

    @property
    def pad_area(self) -> float:
        """Both pad faces of the whole disc [m2]."""
        inner = HAT + CORNER
        return math.pi * (2 * OUTER**2 - inner**2 - INNER**2) * 1e-6


def write_step(disc: Disc, path: Path) -> float:
    """Export a quarter of *disc*; its volume [mm3]."""
    values = [f"{name}={value}" for name, value in asdict(disc).items()]
    environment = {"HOME": os.environ["HOME"], "PYTHONPATH": str(FREECAD_ENV / "lib")}
    environment["PATH"] = f"{FREECAD_ENV / 'bin'}:/usr/bin:/bin"
    command = [str(FREECAD_ENV / "bin/python"), str(HERE / "freecad_part.py")]
    command += [str(HERE / "disc.FCStd"), "disc", str(path), *values]
    done = subprocess.run(command, env=environment, capture_output=True, text=True)
    lines = [line for line in done.stdout.splitlines() if line.startswith("volume ")]
    if done.returncode or not lines:
        raise RuntimeError(f"FreeCAD failed for {disc}:\n{done.stdout}{done.stderr}")
    return float(lines[0].split()[1])


def write_mesh(disc: Disc, step: Path, path: Path, size: float) -> None:
    """Mesh the quarter with tetrahedra of *size* [mm], smaller at rounded corners.

    Patches: ``pads``, ``mount`` (the top of the hat), ``hat`` (its wall with both rounded
    corners), ``cut_x`` and ``cut_y`` (the symmetry planes) and ``wall``, everything else.
    """

    def plane(axis: int, value: float):  # noqa: ANN202
        def matches(centre: np.ndarray, normal: np.ndarray) -> bool:
            return bool(abs(centre[axis] - value) < 1e-4 and abs(abs(normal[axis]) - 1) < 1e-4)

        return matches

    def hat(centre: np.ndarray, normal: np.ndarray) -> bool:
        # by the centre of a quarter ring, which lies at 0.9 of its radius
        above_gap = centre[2] > disc.t_ring + disc.gap + 1
        return bool(above_gap and 45 < math.hypot(centre[0], centre[1]) < 70)

    lower, upper = plane(2, disc.wear), plane(2, disc.pad_top)
    patches = {
        "pads": lambda centre, normal: lower(centre, normal) or upper(centre, normal),
        "mount": plane(2, disc.hat_top),
        "cut_x": plane(0, 0.0),
        "cut_y": plane(1, 0.0),
        "hat": hat,
    }
    gmsh.initialize()  # before step_to_msh does, which then keeps the option
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", CELLS_PER_CIRCLE)
    step_to_msh(step, path, size, patches)
