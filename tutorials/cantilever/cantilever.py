# no ``from __future__ import annotations``: GEMSEO's discipline reads the local class Layout
"""Half a 3D cantilever as a GEMSEO discipline: a density per cell in, compliance and volume out."""

from pathlib import Path
from typing import Annotated

import numpy as np
from gemseo_neofoam import NeoFoamDiscipline, Variables
from mesh import SIZE, cells, write_mesh
from neofoam.tooling.casebuild import CaseDir, Pipeline, from_template, patch
from neofoam_fem.io.field_io import write_uniform
from pydantic import Field

TEMPLATE = Path(__file__).parent / "case"
#: the share of the cantilever that may be filled
FRACTION = 0.2
#: the filter radius in cells
RADIUS = 1.5
#: the load on the half and the stiffness of the case, for a compliance without a unit
LOAD, YOUNGS_MODULUS = 1e3, 210e9  # [N], [Pa]

Density = Annotated[float, Field(ge=0.0, le=1.0)]


class Response(Variables):
    compliance: float = Field(description="how far the load moves, without a unit [-]")
    volume: float = Field(description="the filled share of the cantilever [-]")


def layout(cells_up: int) -> type[Variables]:
    """The input of the case: a density for each cell of the mesh."""

    class Layout(Variables):
        density: tuple[Density, ...] = (FRACTION,) * int(np.prod(cells(cells_up)))

    return Layout


def discipline(
    inputs: type[Variables], run_root: Path, cells_up: int, processes: int
) -> NeoFoamDiscipline:
    """The cantilever with *cells_up* cells over its height, each solve on *processes*."""
    cell = SIZE[1] / cells_up
    # force squared over stiffness and length: the compliance of a cube of the cantilever's height
    unit = LOAD**2 / (YOUNGS_MODULUS * SIZE[1])

    def cantilever(design: inputs) -> Pipeline:  # type: ignore[valid-type]
        def write_inputs(case: CaseDir) -> None:
            write_mesh(case.path / "constant/cantilever.msh", cells_up)
            np.save(case.path / "constant/density.npy", np.array(design.density))
            write_uniform(
                case.path / "0/fieldData.vtkhdf",
                {
                    "D/internalField": [0.0, 0.0, 0.0],
                    "D/symmetry/value": 0.0,
                    "D/load/traction": [0.0, -LOAD / (cell * SIZE[2]), 0.0],
                },
            )

        settings = {
            "mechanical.density.filter_radius": RADIUS * cell,
        }
        return from_template(TEMPLATE) | patch("constant/solid.yaml", settings) | write_inputs

    def solved(case: Path, name: str) -> tuple[float, np.ndarray]:
        scale = unit if name == "compliance" else 1.0
        with np.load(case / f"results/gradients/{name}.npz") as file:
            return float(file["value"]) / scale, file["density"] / scale

    def read(case: Path) -> Response:
        return Response(**{name: solved(case, name)[0] for name in Response.model_fields})

    def gradients(case: Path, _design: Variables) -> dict[str, dict[str, np.ndarray]]:
        return {name: {"density": solved(case, name)[1]} for name in Response.model_fields}

    return NeoFoamDiscipline(cantilever, "elasticsolid", read, run_root, gradients, processes)
