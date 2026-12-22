"""Half an MBB beam as a GEMSEO discipline: a density per cell in, flexibility and volume out."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import numpy as np
from gemseo_neofoam import NeoFoamDiscipline, Variables
from mesh import LENGTH, write_mesh
from neofoam.tooling.casebuild import CaseDir, Pipeline, from_template
from neofoam_fem.io.field_io import write_uniform
from pydantic import Field

TEMPLATE = Path(__file__).parent / "case"
#: the mesh, and the share of the beam that may be filled
CELLS_UP, FRACTION = 50, 0.5
CELLS = round(CELLS_UP * LENGTH) * CELLS_UP
#: the total load and the stiffness of the case, for a compliance without a unit
LOAD, YOUNGS_MODULUS = 1e3, 210e9  # [N/m], [Pa]
UNIT = LOAD**2 / YOUNGS_MODULUS

Density = Annotated[float, Field(ge=0.0, le=1.0)]


class Layout(Variables):
    density: tuple[Density, ...] = Field((FRACTION,) * CELLS, description="1: filled, 0: empty")


class Beam(Variables):
    compliance: float = Field(description="how far the load moves, without a unit [-]")
    volume: float = Field(description="the filled share of the beam [-]")


def beam(layout: Layout) -> Pipeline:
    """The case for *layout*: the template, its mesh and the densities."""

    def write_inputs(case: CaseDir) -> None:
        write_mesh(case.path / "constant/beam.msh", CELLS_UP)
        np.save(case.path / "constant/density.npy", np.array(layout.density))

        write_uniform(
            case.path / "0/fieldData.vtkhdf",
            {
                "D/internalField": [0.0, 0.0],
                "D/symmetry/value": 0.0,
                "D/roller/value": 0.0,
                "D/load/traction": [0.0, -LOAD * CELLS_UP],  # on one cell's edge
            },
        )

    return from_template(TEMPLATE) | write_inputs


def read(case: Path) -> Beam:
    return Beam(compliance=_solved(case, "compliance")[0], volume=_solved(case, "volume")[0])


def gradients(case: Path, _layout: Layout) -> dict[str, dict[str, np.ndarray]]:
    """Both derivatives come straight from the solver, its filter included."""
    return {name: {"density": _solved(case, name)[1]} for name in ("compliance", "volume")}


def _solved(case: Path, name: str) -> tuple[float, np.ndarray]:
    """The value of *name* and its derivative by the densities."""
    unit = UNIT if name == "compliance" else 1.0
    with np.load(case / f"results/gradients/{name}.npz") as file:
        return float(file["value"]) / unit, file["density"] / unit


def discipline(run_root: Path) -> NeoFoamDiscipline:
    return NeoFoamDiscipline(beam, "elasticsolid", read, run_root, gradients)
