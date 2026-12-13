# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 NeoFOAM authors

"""Time the assembly of the solvers' equations (see ``building_blocks.py``).

The expressions are those of ``momentum`` and ``continuity`` in NeoFOAM's pimpleAlgorithm.py, and
of ``correct_k`` and ``correct_omega`` in its kOmegaSST.py; the result compared between the
backends is ``A x - b``.
"""

from typing import Any

import neon._neon as nn
import numpy as np

from neofoam_tutorials.solvers.block_inputs import (
    assemble_k,
    assemble_k_openfoam,
    assemble_momentum,
    assemble_momentum_openfoam,
    assemble_omega,
    assemble_omega_openfoam,
    assemble_pressure,
    assemble_pressure_openfoam,
)
from neofoam_tutorials.solvers.building_blocks import Block, run


def _residual(s: Any, equation: Any, field: Any) -> Any:
    """``A x - b`` per volume."""
    if hasattr(equation, "residual"):
        cells = field.internal_vector().size()
        if field is not s.U:
            result = nn.ScalarVector(s.rt.executor, cells, 0.0)
        else:
            result = nn.VectorVector(s.rt.executor, cells, nn.Vec3(0, 0, 0))
        equation.residual(result)
        volumes = np.asarray(s.rt.nf_mesh.cell_volumes.copy_to_host())
        return (np.asarray(result.copy_to_host()).T / volumes).T
    values = np.asarray(field.internalField())
    diagonal, rest = (
        np.asarray(x.ref().internalField()).copy() for x in (equation.A(), equation.H())
    )
    return (diagonal * values.T).T - rest


def _pressure_residual(s: Any, equation: Any) -> Any:
    return _residual(s, equation, s.p)


def _momentum_residual(s: Any, equation: Any) -> Any:
    return _residual(s, equation, s.U)


def _k_residual(s: Any, equation: Any) -> Any:
    return _residual(s, equation, s.k)


def _omega_residual(s: Any, equation: Any) -> Any:
    return _residual(s, equation, s.omega)


BLOCKS = {
    "pressure": Block(
        neon=assemble_pressure, openfoam=assemble_pressure_openfoam, values=_pressure_residual
    ),
    "momentum": Block(
        neon=assemble_momentum, openfoam=assemble_momentum_openfoam, values=_momentum_residual
    ),
    "k": Block(neon=assemble_k, openfoam=assemble_k_openfoam, values=_k_residual),
    "omega": Block(neon=assemble_omega, openfoam=assemble_omega_openfoam, values=_omega_residual),
}

if __name__ == "__main__":
    run(BLOCKS)
