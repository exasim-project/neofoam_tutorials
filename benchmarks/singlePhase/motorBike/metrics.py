"""motorBike's metrics per SIMPLE iteration, from ``log.solver`` and the written fields.

Per iteration (``Time``), from the log (:mod:`neofoam_tutorials.solver_log`):

* ``Ux_res``, ``Uy_res``, ``Uz_res``, ``p_res``, ``k_res``, ``omega_res`` -- the initial
  residuals; ``clock_s`` -- the ``ClockTime`` (whole seconds).

Of the whole run (every row):

* ``iterations`` -- the first iteration whose residuals all meet :data:`TOLERANCE`, NaN if
  none does; ``wall_s`` the last ``ClockTime``, ``time_per_iteration_s`` = wall_s /
  iterations run;
* ``nCells``.

At the written iterations (forward filled), from ``p``, ``U`` and ``nut``, as OpenFOAM's
``forceCoeffs`` of the tutorial (patches ``motorBikeGroup``, magUInf 20, Aref 0.75,
rhoInf 1, drag along x, lift along z):

* ``Cd``, ``Cl`` -- the drag and lift coefficients, ``F / (0.5 magUInf^2 Aref)``;
* ``Cd_p``, ``Cd_v`` -- the pressure and the viscous part of ``Cd``.

The pressure force is ``sum(p Sf)`` over the bike's faces (``p`` is zero-gradient there:
the owner cell's value). The viscous force is the wall shear of the near-wall velocity,
``sum(|Sf| nuEff U_t / (n . d))``, with ``nuEff = nu + nut`` of the wall function on the
face, ``U_t`` the owner cell's velocity tangential to the face, ``d`` from the cell centre
to the face centre. On OpenFOAM's simpleFoam runs of both meshes, ``Cd`` and ``Cl`` agree
with OpenFOAM's ``forceCoeffs`` to 0.3 %.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from foamlib import FoamFile

from neofoam_tutorials import solver_log
from neofoam_tutorials.foam import PolyMesh, read_internal_field
from neofoam_tutorials.suite.workflow import time_directories

NU = 1.5e-05
U_INF, A_REF = 20.0, 0.75
GROUP = "motorBikeGroup"
#: OpenFOAM's tutorial has no residualControl: the tolerance of the linear solvers' l1
#: scaled residuals is not a convergence measure, so this is the common 1e-3 of SIMPLE
TOLERANCE = {"Ux": 1e-3, "Uy": 1e-3, "Uz": 1e-3, "p": 1e-3, "k": 1e-3, "omega": 1e-3}


def bike_patches(case: Path) -> dict[str, np.ndarray]:
    """The faces of each patch in :data:`GROUP`, by patch name."""
    patches = dict(FoamFile(case / "constant" / "polyMesh" / "boundary")[None])
    return {
        name: np.arange(patch["startFace"], patch["startFace"] + patch["nFaces"])
        for name, patch in patches.items()
        if GROUP in patch.get("inGroups", [])
    }


def wall_nut(nut_file: Path, patches: dict[str, np.ndarray]) -> np.ndarray:
    """``nut`` on the bike's faces, in the order of ``patches``, from the field's patch values."""
    boundary = FoamFile(nut_file)["boundaryField"]
    values = []
    for name, faces in patches.items():
        value = np.asarray(boundary[name].get("value", 0.0), dtype=float)
        values.append(np.broadcast_to(value, (len(faces),)))
    return np.concatenate(values)


def forces(
    mesh: PolyMesh, faces: np.ndarray, p: np.ndarray, u: np.ndarray, nut: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """The pressure and the viscous force on ``faces`` (kinematic, rho = 1)."""
    sf = mesh.face_areas[faces]
    mag_sf = np.linalg.norm(sf, axis=1)
    normal = sf / mag_sf[:, None]
    owner = mesh.owner[faces]
    pressure = (p[owner, None] * sf).sum(axis=0)
    u_owner = u[owner]
    u_tangential = u_owner - (u_owner * normal).sum(axis=1)[:, None] * normal
    distance = ((mesh.face_centres[faces] - mesh.cell_centres[owner]) * normal).sum(axis=1)
    shear = ((NU + nut) * mag_sf / distance)[:, None] * u_tangential
    return pressure, shear.sum(axis=0)


def coefficients(pressure: np.ndarray, viscous: np.ndarray) -> dict[str, float]:
    dynamic = 0.5 * U_INF**2 * A_REF
    total = pressure + viscous
    return {
        "Cd": total[0] / dynamic,
        "Cl": total[2] / dynamic,
        "Cd_p": pressure[0] / dynamic,
        "Cd_v": viscous[0] / dynamic,
    }


def metrics(case: Path) -> pd.DataFrame:
    mesh = PolyMesh.read(case)
    n = mesh.n_cells
    patches = bike_patches(case)
    faces = np.concatenate(list(patches.values()))

    table = solver_log.residuals(case / "log.solver", list(TOLERANCE))
    table["iterations"] = solver_log.converged_at(table, TOLERANCE)
    table["wall_s"] = table["clock_s"].iloc[-1]
    table["time_per_iteration_s"] = table["wall_s"] / len(table)
    table["nCells"] = float(n)
    for time in time_directories(case):
        if float(time.name) == 0 or not (time / "U").is_file():
            continue
        p = read_internal_field(time / "p", n)
        u = read_internal_field(time / "U", n)
        nut = wall_nut(time / "nut", patches)
        row = table["Time"] == float(time.name)
        for column, value in coefficients(*forces(mesh, faces, p, u, nut)).items():
            table.loc[row, column] = value
    columns = ["Cd", "Cl", "Cd_p", "Cd_v"]
    table[columns] = table[columns].ffill()
    return table
