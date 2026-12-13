# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 NeoFOAM authors

"""Time the solution of the pressure equation (see ``building_blocks.py``).

A call assembles the equation, sets the linear solver up and iterates, as in the solver. The
iterations are counted, as their number and not the code decides most of the time.
"""

from typing import Any

from neofoam_tutorials.solvers.block_inputs import (
    assemble_pressure_openfoam,
    pressure_equation,
)
from neofoam_tutorials.solvers.building_blocks import Block, run


def _solve(s: Any) -> Any:
    equation = pressure_equation(s)
    equation.set_reference(0, 0.0)
    return equation.solve()


def _solve_openfoam(s: Any) -> Any:
    equation = assemble_pressure_openfoam(s)
    equation.setReference(0, 0.0, False)
    equation.solve(s.p.select(False))
    return s.mesh


def _pressure(s: Any, _: Any) -> Any:
    return s.p


def _details(solved: Any) -> dict[str, float]:
    """The iterations; *solved*: NeoN's solver statistics or OpenFOAM's mesh, which has them."""
    if hasattr(solved, "solverPerformanceDict"):
        solves = solved.solverPerformanceDict().lookupSolverPerformanceScalarList("p")
        return {"iterations": solves[len(solves) - 1].nIterations()}
    return {"iterations": solved.entries[0].num_iter}


BLOCKS = {
    "solve": Block(
        neon=_solve,
        openfoam=_solve_openfoam,
        restore="p",
        values=_pressure,
        details=_details,
    ),
}

if __name__ == "__main__":
    run(BLOCKS)
