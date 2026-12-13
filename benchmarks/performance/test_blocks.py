# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 NeoFOAM authors

"""blocks.csv lists the NeoN calls of the solver, so that no building block is forgotten.

It is compared with the text of NeoFOAM's pimpleAlgorithm.py: a call that is new, renamed or
removed there fails here. The solver is not imported, as that needs no GPU or OpenFOAM.
"""

import re
from importlib.util import find_spec
from pathlib import Path

import pandas as pd

BLOCKS = pd.read_csv(Path(__file__).parent / "blocks.csv")


def _solver_code() -> str:
    """The solver's lines without comments and docstrings."""
    package = find_spec("neofoam")
    assert package is not None and package.submodule_search_locations is not None
    for folder in package.submodule_search_locations:
        path = Path(
            folder, "solver/incompressibleFluidNeoN/models/pressure_velocity/pimpleAlgorithm.py"
        )
        if path.is_file():
            text = re.sub(r'""".*?"""', "", path.read_text(), flags=re.DOTALL)
            return "\n".join(line.split("#")[0] for line in text.splitlines())
    raise FileNotFoundError("pimpleAlgorithm.py of the installed NeoFOAM")


def test_blocks_lists_every_neon_call_of_the_solver() -> None:
    calls = set(re.findall(r"\b(?:nfb|nn)\.[\w.]+\(", _solver_code()))
    assert calls - set(BLOCKS["solver_code"]) == set()


def test_blocks_lists_only_code_the_solver_has() -> None:
    code = _solver_code()
    assert [text for text in BLOCKS["solver_code"] if text not in code] == []
