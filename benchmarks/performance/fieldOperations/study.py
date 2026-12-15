# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 NeoFOAM authors

"""Time of the field operations around the pressure equation, OpenFOAM (pybFoam) against NeoN.

Every row of runs.csv runs ``field_operation_benchmark.py`` on a mesh of ../mesh.csv.
``python study.py`` runs the study into ``results/work``: ``blocks.csv``.
"""

import sys
from pathlib import Path
from typing import Annotated

from neofoam.tooling.study import Out, Runs

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from block_study import LAST_START, block_study, gather, run_again  # noqa: E402


def compare(runs: Annotated[Runs, LAST_START], table: Annotated[Path, Out("blocks.csv")]) -> None:
    """Gather every run."""
    gather(runs, table)


study = block_study("field_operation_benchmark.py", compare, HERE)

if __name__ == "__main__":
    run_again(study)
