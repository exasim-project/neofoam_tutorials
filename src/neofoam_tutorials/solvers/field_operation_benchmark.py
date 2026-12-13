# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 NeoFOAM authors

"""Time the field operations around the pressure equation (see ``building_blocks.py``)."""

from typing import Any

import numpy as np
import pybFoam as pyf
from neofoam import neofoam_bindings as nfb
from pybFoam import fvc

from neofoam_tutorials.solvers.building_blocks import Block, run


def _rau_and_hbya(s: Any) -> Any:
    rau = pyf.volScalarField(pyf.Word("rAU"), 1.0 / s.UEqn.A())
    return rau, pyf.volVectorField(rau * s.UEqn.H())


def _constrain_hbya(s: Any) -> Any:
    nfb.constrain_hbya(s.U, s.p, s.hByA)
    return s.hByA


def _update_face_velocity(s: Any) -> Any:
    nfb.update_face_velocity(s.phiHbyA, s.pEqn, s.phi)
    return s.phi


def _update_face_velocity_openfoam(s: Any) -> Any:
    s.phi.assign(s.phiHbyA - s.pEqn.flux())
    return s.phi


def _sum_local(_: Any, errors: tuple[float, float]) -> Any:
    """The global error is only round-off."""
    return np.array(errors[0])


def _update_velocity(s: Any) -> Any:
    nfb.update_velocity(s.hByA, s.rAU, s.p, s.U, s.rt)
    return s.U


def _update_velocity_openfoam(s: Any) -> Any:
    s.U.assign(s.hByA - s.rAU * fvc.grad(s.p))
    return s.U


BLOCKS = {
    "rAU_and_HbyA": Block(
        neon=lambda s: nfb.compute_rau_and_hbya(s.UEqn),
        openfoam=_rau_and_hbya,
    ),
    "constrain_HbyA": Block(
        neon=_constrain_hbya,
        openfoam=lambda s: pyf.volVectorField(pyf.constrainHbyA(1.0 * s.hByA, s.U, s.p)),
    ),
    "interpolate": Block(
        neon=lambda s: s.surf_interp.interpolate(s.rAU),
        openfoam=lambda s: pyf.surfaceScalarField(fvc.interpolate(s.rAU)),
    ),
    "flux": Block(
        neon=lambda s: nfb.flux(s.hByA),
        openfoam=lambda s: pyf.surfaceScalarField(fvc.flux(s.hByA)),
    ),
    "ddt_flux_correction": Block(
        neon=lambda s: nfb.ddt_flux_corr(s.U, s.phi, s.rt.dt, s.ddt_scheme),
        openfoam=lambda s: pyf.surfaceScalarField(fvc.ddtCorr(s.U, s.phi)),
    ),
    "update_velocity": Block(
        neon=_update_velocity,
        openfoam=_update_velocity_openfoam,
        restore="U",
    ),
    "continuity_error": Block(
        neon=lambda s: nfb.compute_continuity_error(s.phi, s.rt),
        openfoam=lambda s: pyf.computeContinuityErrors(s.phi),
        values=_sum_local,
    ),
    # last: it changes phi
    "update_face_velocity": Block(
        neon=_update_face_velocity,
        openfoam=_update_face_velocity_openfoam,
    ),
}

if __name__ == "__main__":
    run(BLOCKS)
