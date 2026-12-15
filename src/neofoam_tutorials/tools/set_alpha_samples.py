"""``setAlphaSamples``: the inputs of TwoPhaseFlow's ``reconstructInterface`` as a preprocess tool.

Writes N samples of the shape of ``system/setAlphaFieldDict`` (``cylinder`` or ``sphere``)
into the time directories ``1`` ... ``N``, sample ``i`` moved to the ``i``-th centre
``reconstructInterface`` draws (:func:`..solvers.reconstruction_io.sample_centres`), cut
with NeoFOAM's ``cutCellIso`` (:func:`neofoam.preprocess.iso_volume_fractions`). The start
time's field is left as it was. NeoFOAM's ``setAlphaField`` tool sets the start time only::

    tools:
      - tool: blockMesh
      - tool: setAlphaSamples
        depends_on: [blockMesh]
        samples: 10

Registered through the ``neofoam.plugins`` entry point (pyproject).
"""

# NB: no ``from __future__ import annotations`` -- the tool's step config is the live
# annotation of its build function.

import shutil
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, PositiveInt


class SetAlphaSamplesStep(BaseModel):
    """Write ``samples`` fields of ``system/setAlphaFieldDict``'s shape into ``1`` ... N."""

    tool: Literal["setAlphaSamples"]
    samples: PositiveInt


def set_alpha_samples(mesh: Any, samples: int) -> None:
    """Write the samples (run from the case; the field must exist at the start time)."""
    import numpy as np
    from neofoam.preprocess import iso_volume_fractions
    from neofoam.preprocess.apply import apply_volume_fractions

    from ..solvers.reconstruction_io import alpha_name, sample_centres, sample_shape

    case = Path(".")
    name = alpha_name(case)
    start = case / str(mesh.time().timeName())
    original = (start / name).read_bytes()
    points = np.asarray(mesh.points(), dtype=float)
    for index, centre in enumerate(sample_centres(case, samples), start=1):
        (start / name).write_bytes(original)
        values = sample_shape(case, centre).value(points)
        apply_volume_fractions(mesh, {name: iso_volume_fractions(mesh, values)})
        (case / str(index)).mkdir(exist_ok=True)
        shutil.move(start / name, case / str(index) / name)
    (start / name).write_bytes(original)


def _register() -> None:
    from neofoam.framework.initialization import InitStep
    from neofoam.framework.tools import Tool
    from neofoam.tools.registry import register_tool

    tool = Tool("setAlphaSamples", consumes_mesh=True)

    @tool.build  # type: ignore[untyped-decorator]
    def _build(cfg: SetAlphaSamplesStep) -> list[InitStep]:
        def run(ctx: dict[str, Any]) -> Any:
            mesh = ctx["_prev_mesh"]
            set_alpha_samples(mesh, cfg.samples)
            return mesh

        return [InitStep(name="preprocess.setAlphaSamples", initializer=run)]

    register_tool(tool)


_register()
