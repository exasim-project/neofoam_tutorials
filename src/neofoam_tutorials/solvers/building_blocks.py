# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 NeoFOAM authors

"""Time single building blocks of NeoFOAM's pressure-velocity solvers; no solver runs.

``equation_benchmark.py`` and ``field_operation_benchmark.py`` each define a table of
:class:`Block` and call :func:`run`, which creates the inputs (``block_inputs.py``) and calls
every block ``CALLS`` times. The first argument is the output folder: ``blocks.csv`` gets the
median time of each block. With a second argument ``values``, ``<block>.npz`` gets its result.
"""

import csv
import statistics
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple, Optional

import neon._neon as nn
import numpy as np
from neofoam import neofoam_bindings as nfb

from neofoam_tutorials.solvers.block_inputs import create_inputs

CALLS = 13
#: the first calls allocate and fill caches
DROPPED = 3


class Block(NamedTuple):
    """One building block: the call of the NeoN solver and the same with OpenFOAM.

    ``restore`` names the input the call changes; it is reset, untimed, before every call.
    ``values`` gives the arrays to compare from the inputs and a result that is no field;
    ``details`` gives more columns of ``blocks.csv`` from every result (their medians).
    """

    neon: Callable[[Any], Any]
    openfoam: Callable[[Any], Any]
    restore: Optional[str] = None
    values: Optional[Callable[[Any, Any], Any]] = None
    details: Optional[Callable[[Any], dict[str, float]]] = None


def run(blocks: dict[str, Block]) -> None:
    """Time *blocks* on the case in the working directory."""
    folder = Path(sys.argv[1])
    folder.mkdir()
    inputs = create_inputs()
    neon = hasattr(inputs, "rt")
    wait = _gpu_wait(inputs.rt) if neon else lambda: None

    rows: list[dict[str, Any]] = []
    for name, block in blocks.items():
        measured, result = _measure(block, block.neon if neon else block.openfoam, inputs, wait)
        rows.append({"block": name, **measured})
        if "values" not in sys.argv[2:]:
            continue
        fields = block.values(inputs, result) if block.values else result
        arrays = [_host_values(x) for x in (fields if isinstance(fields, tuple) else (fields,))]
        np.savez(folder / f"{name}.npz", *arrays)
    with (folder / "blocks.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, rows[0])
        writer.writeheader()
        writer.writerows(rows)


def _gpu_wait(runtime: Any) -> Callable[[], Any]:
    """A call that returns when all kernels are done: a copy to the host waits for them."""
    flag = nn.ScalarVector(runtime.executor, 1, 0.0)
    return lambda: flag.copy_to_host()


def _measure(
    block: Block, call: Callable[[Any], Any], inputs: Any, wait: Callable[[], Any]
) -> tuple[dict[str, float], Any]:
    """The medians of *call* and its last result."""
    changed = getattr(inputs, block.restore) if block.restore else None
    saved = _copy(inputs, block.restore) if block.restore else None
    calls = []
    for _ in range(CALLS):
        if changed is not None:
            _reset(changed, saved)
        wait()
        start = time.perf_counter()
        result = call(inputs)
        wait()
        seconds = {"seconds": time.perf_counter() - start}
        calls.append(seconds | (block.details(result) if block.details else {}))
    medians = {key: statistics.median(c[key] for c in calls[DROPPED:]) for key in calls[0]}
    return medians, result


def _host_values(field: Any) -> Any:
    """A copy of the internal values of a NeoN or an OpenFOAM field; an array as it is."""
    if isinstance(field, np.ndarray):
        return field
    if hasattr(field, "internal_vector"):
        return np.asarray(field.internal_vector().copy_to_host()).copy()
    # np.array does not copy a pybFoam field
    return np.asarray(field.internalField()).copy()


def _copy(inputs: Any, name: str) -> Any:
    """A copy of the vector field *name*: a NeoN field, or the cell values of an OpenFOAM one."""
    field = getattr(inputs, name)
    if not hasattr(field, "internal_vector"):
        return _host_values(field)
    copy = nfb.read_vector_volume_field(inputs.rt, name)
    copy[:] = field
    return copy


def _reset(field: Any, saved: Any) -> None:
    """Set *field* to the copy of :func:`_copy`."""
    if hasattr(field, "internal_vector"):
        field[:] = saved
        return
    np.asarray(field.internalField())[:] = saved
    field.correctBoundaryConditions()
