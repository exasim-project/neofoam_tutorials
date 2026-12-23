"""The plate with an elliptical hole as a GEMSEO discipline: half axes in, peak stress out."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from gemseo_neofoam import NeoFoamDiscipline, Variables
from geometry import node_movement, write_mesh
from neofoam.tooling.casebuild import CaseDir, Pipeline, from_template
from neofoam_fem.io.field_io import write_uniform
from pydantic import Field

TEMPLATE = Path(__file__).parent / "case"
PULL_X = 100e6
PULL_Y = 50e6
GRADIENT = "results/gradients/peak_stress.npz"


class Hole(Variables):
    width: float = Field(10.0, ge=6.0, le=20.0, description="half axis along x [mm]")
    height: float = Field(10.0, ge=6.0, le=20.0, description="half axis along y [mm]")


class Stress(Variables):
    peak_stress: float = Field(description="smooth highest von Mises stress on the hole [MPa]")


def plate(hole: Hole) -> Pipeline:
    """The case for *hole*: the template with a mesh of its own."""

    def mesh(case: CaseDir) -> None:
        write_mesh(case.path / "constant/plate.msh", hole.width, hole.height)
        write_uniform(
            case.path / "0/fieldData.vtkhdf",
            {
                "D/internalField": [0.0, 0.0],
                "D/right/traction": [PULL_X, 0.0],
                "D/top/traction": [0.0, PULL_Y],
                "D/cut_x/value": 0.0,
                "D/cut_y/value": 0.0,
            },
        )

    return from_template(TEMPLATE) | mesh


def stress(case: Path) -> Stress:
    with np.load(case / GRADIENT) as solved:
        return Stress(peak_stress=float(solved["value"]) / 1e6)


def stress_gradient(case: Path, hole: Hole) -> dict[str, dict[str, float]]:
    """The chain rule: the stress by the nodes (neofoam_fem), the nodes by the half axes."""
    with np.load(case / GRADIENT) as solved:
        by_node = solved["nodes"] / 1e6
    movement = node_movement(hole.width, hole.height)
    width, height = (float((by_node * moved[: len(by_node)]).sum()) for moved in movement)
    return {"peak_stress": {"width": width, "height": height}}


def discipline(run_root: Path) -> NeoFoamDiscipline:
    return NeoFoamDiscipline(plate, "elasticsolid", stress, run_root, stress_gradient)
