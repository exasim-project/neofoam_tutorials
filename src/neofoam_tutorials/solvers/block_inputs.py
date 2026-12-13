# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 NeoFOAM authors

"""The inputs of the building blocks: fields of a formula on the case's unit box, no solver run.

U is a vortex without divergence that is zero on the walls, and was half of that a time step ago;
p is a cosine. The other inputs follow from them with the calls of NeoFOAM's
pimpleAlgorithm.py, so that every block gets what it gets in the solver.
"""

from types import SimpleNamespace
from typing import Any

import neon._neon as nn
import numpy as np
import pybFoam as pyf
from neofoam import neofoam_bindings as nfb
from neofoam.linear_solvers.ginkgo.neon import build_neon_solver_settings
from neofoam.solver.neon_runtime import ensure_neon_initialized, requested_executor
from neofoam.turbulence.stress import LinearViscousStress
from pybFoam import fvc, fvm

NU = 0.01


def velocity_and_pressure(centres: Any) -> tuple[Any, Any]:
    """U and p at the cell *centres*."""
    x, y, z = np.pi * centres.T
    vortex = np.sin(z) ** 2 * np.array(
        [np.sin(x) ** 2 * np.sin(2 * y), -np.sin(2 * x) * np.sin(y) ** 2, 0 * x]
    )
    return vortex.T, np.cos(x) * np.cos(y) * np.cos(z)


def _write_fields(mesh: Any) -> tuple[Any, Any]:
    """OpenFOAM's U and p, also written to the start time, where NeoN reads them."""
    fields: tuple[Any, Any] = (
        pyf.volVectorField.read_field(mesh, "U"),
        pyf.volScalarField.read_field(mesh, "p"),
    )
    values = velocity_and_pressure(np.asarray(mesh.C().internalField()))
    for field, cells in zip(fields, values, strict=True):
        np.asarray(field.internalField())[:] = cells
        field.correctBoundaryConditions()
        pyf.write(field)
    return fields


def create_inputs() -> Any:
    """The inputs for the case in the working directory, for the ``executor`` it selects."""
    args = pyf.argList(["buildingBlocks"])
    time = pyf.Time(args)
    executor = requested_executor()
    inputs = _openfoam_inputs(time) if executor == "pybFoam" else _neon_inputs(time, executor)
    inputs.keep_alive = (args, time)
    return inputs


def _neon_inputs(time: Any, executor: str) -> Any:
    ensure_neon_initialized(["buildingBlocks"])
    s = SimpleNamespace(rt=nfb.create_adapter_run_time(time, executor))
    s.rt.fv_schemes_dict = nfb.map_fv_schemes(s.rt.fv_schemes_dict)
    build_neon_solver_settings(s.rt.fv_solution_dict.subDict("solvers"), ["p", "U"])
    velocity, _ = _write_fields(s.rt.mesh)

    s.U = nfb.read_vector_volume_field(s.rt, "U")
    s.p = nfb.read_scalar_volume_field(s.rt, "p")
    s.phi = nfb.create_phi(s.rt, "U")
    nfb.copy_from_host(nn.old_time(s.U), np.asarray(velocity.internalField()) / 2)
    nn.old_time(s.phi)  # creates it, as a copy of phi
    s.nu = nfb.create_uniform_volume_field(s.rt, "nu", NU)
    s.nut = nfb.create_uniform_volume_field(s.rt, "nut", 0.0)
    s.nuEff = nfb.create_uniform_surface_field(s.rt, "nuEff", NU)
    s.grad_op = nfb.GradScheme(s.rt, "U")

    s.UEqn = assemble_momentum(s)
    s.ddt_scheme = s.UEqn.ddt_scheme()
    s.rAU, s.hByA = nfb.compute_rau_and_hbya(s.UEqn)
    nfb.constrain_hbya(s.U, s.p, s.hByA)
    s.surf_interp = nn.SurfaceInterpolationScalar(
        s.rt.executor, s.rt.nf_mesh, nn.TokenList(["linear"])
    )
    s.rAUf = s.surf_interp.interpolate(s.rAU)
    s.rAUf.name = "rAUf"
    s.phiHbyA = nfb.flux(s.hByA) + s.rAUf * nfb.ddt_flux_corr(s.U, s.phi, s.rt.dt, s.ddt_scheme)
    s.pEqn = assemble_pressure(s)
    return s


def _openfoam_inputs(time: Any) -> Any:
    s = SimpleNamespace(mesh=pyf.fvMesh(time))
    s.U, s.p = _write_fields(s.mesh)
    s.phi = pyf.createPhi(s.U)
    np.asarray(s.U.oldTime().internalField())[:] = np.asarray(s.U.internalField()) / 2
    nu = pyf.dimensionedScalar(pyf.Word("nu"), pyf.dimViscosity, NU)
    s.stress = LinearViscousStress()
    s.stress.update(SimpleNamespace(fields={"nu": nu}))

    s.UEqn = assemble_momentum_openfoam(s)
    s.rAU = pyf.volScalarField(pyf.Word("rAU"), 1.0 / s.UEqn.A())
    s.hByA = pyf.volVectorField(pyf.constrainHbyA(s.rAU * s.UEqn.H(), s.U, s.p))
    s.rAUf = pyf.surfaceScalarField(pyf.Word("rAUf"), fvc.interpolate(s.rAU))
    s.phiHbyA = pyf.surfaceScalarField(
        pyf.Word("phiHbyA"), fvc.flux(s.hByA) + s.rAUf * fvc.ddtCorr(s.U, s.phi)
    )
    s.pEqn = assemble_pressure_openfoam(s)
    return s


def assemble_momentum(s: Any) -> Any:
    grad_u = s.grad_op.grad_tensor(s.U)
    equation = nfb.PDESolverVec3(
        nn.imp.ddt(s.U)
        + nn.imp.div(s.phi, s.U)
        - nn.imp.laplacian(s.nuEff, s.U)
        + nfb.viscous_stress(s.nu, s.nut, grad_u),
        s.U,
        s.rt,
    )
    equation.assemble()
    return equation


def assemble_momentum_openfoam(s: Any) -> Any:
    return pyf.fvVectorMatrix(fvm.ddt(s.U) + fvm.div(s.phi, s.U) + s.stress.divDevReff(s.U))


def pressure_equation(s: Any) -> Any:
    return nfb.PDESolverScalar(
        nn.imp.laplacian(s.rAUf, s.p) - nn.exp.div(s.phiHbyA),
        s.p,
        s.rt,
    )


def assemble_pressure(s: Any) -> Any:
    equation = pressure_equation(s)
    equation.assemble()
    return equation


def assemble_pressure_openfoam(s: Any) -> Any:
    return pyf.fvScalarMatrix(fvm.laplacian(s.rAUf, s.p) - fvc.div(s.phiHbyA))
