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
import pybFoam as pyf
from neofoam import neofoam_bindings as nfb
from pybFoam import fvm

from neofoam_tutorials.solvers.block_inputs import (
    assemble_momentum,
    assemble_momentum_openfoam,
    assemble_pressure,
    assemble_pressure_openfoam,
)
from neofoam_tutorials.solvers.building_blocks import Block, run

#: coefficients of the k-omega SST model
BETA_STAR, BETA, GAMMA = 0.09, 0.075, 5 / 9


def _assemble_k(s: Any) -> Any:
    equation = nfb.PDESolverScalar(
        nn.imp.ddt(s.k)
        + nn.imp.div(s.phi, s.k)
        - nn.imp.laplacian(s.nutf, s.k)
        - nn.exp.source(s.k_production)
        + nn.imp.susp((2 / 3) * s.rate, s.k)
        + nn.imp.source(BETA_STAR * s.omega, s.k),
        s.k,
        s.rt,
    )
    equation.assemble()
    return equation


def _assemble_k_openfoam(s: Any) -> Any:
    return pyf.fvScalarMatrix(
        fvm.ddt(s.k)
        + fvm.div(s.phi, s.k)
        - fvm.laplacian(s.nutf, s.k)
        + fvm.SuSp((2 / 3) * s.rate, s.k)
        + fvm.Sp(BETA_STAR * s.omega, s.k)
        == s.k_production
    )


def _assemble_omega(s: Any) -> Any:
    equation = nfb.PDESolverScalar(
        nn.imp.ddt(s.omega)
        + nn.imp.div(s.phi, s.omega)
        - nn.imp.laplacian(s.nutf, s.omega)
        - nn.exp.source(s.omega_production)
        + nn.imp.susp((2 / 3 * GAMMA) * s.rate, s.omega)
        + nn.imp.source(BETA * s.omega, s.omega)
        + nn.imp.susp(-1.0 * s.rate, s.omega),
        s.omega,
        s.rt,
    )
    equation.assemble()
    return equation


def _assemble_omega_openfoam(s: Any) -> Any:
    return pyf.fvScalarMatrix(
        fvm.ddt(s.omega)
        + fvm.div(s.phi, s.omega)
        - fvm.laplacian(s.nutf, s.omega)
        + fvm.SuSp((2 / 3 * GAMMA) * s.rate, s.omega)
        + fvm.Sp(BETA * s.omega, s.omega)
        + fvm.SuSp(-1.0 * s.rate, s.omega)
        == s.omega_production
    )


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


BLOCKS = {
    "pressure": Block(
        neon=assemble_pressure,
        openfoam=assemble_pressure_openfoam,
        values=lambda s, equation: _residual(s, equation, s.p),
    ),
    "momentum": Block(
        neon=assemble_momentum,
        openfoam=assemble_momentum_openfoam,
        values=lambda s, equation: _residual(s, equation, s.U),
    ),
    "k": Block(
        neon=_assemble_k,
        openfoam=_assemble_k_openfoam,
        values=lambda s, equation: _residual(s, equation, s.k),
    ),
    "omega": Block(
        neon=_assemble_omega,
        openfoam=_assemble_omega_openfoam,
        values=lambda s, equation: _residual(s, equation, s.omega),
    ),
}

if __name__ == "__main__":
    run(BLOCKS)
