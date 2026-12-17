# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 NeoFOAM authors

"""The study's gathering over MPI ranks (``study.py``), on values written by hand.

No solver runs and no MPI: a rank's values are what ``operator_benchmark.py`` writes to
``values/rank<N>.npz``, a span what telemetry writes to ``rank<N>.spans.jsonl``.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

OPERATORS = Path(__file__).resolve().parent
#: how telemetry writes a span's start and end: 2026-12-15T19:39:49.999966Z
TELEMETRY_TIME = "%Y-%m-%dT%H:%M:%S.%fZ"


def _study() -> Any:
    spec = importlib.util.spec_from_file_location("operators_study", OPERATORS / "study.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _span(rank: int, call: int, seconds: float) -> dict[str, Any]:
    """A ``div.explicit`` span of *rank*, the *call*-th, starting a second after the last one."""
    start = pd.Timestamp("2026-12-15T12:00:00") + pd.Timedelta(seconds=call)
    end = start + pd.Timedelta(seconds=seconds)
    return {
        "name": "div.explicit",
        "start_time": start.strftime(TELEMETRY_TIME),
        "end_time": end.strftime(TELEMETRY_TIME),
        "resource": {"attributes": {"mpi.rank": rank}},
    }


def test_merge_ranks_puts_each_value_at_its_global_cell() -> None:
    ranks = [
        {"cells": np.array([2, 0]), "div.explicit": np.array([[20.0], [0.0]])},
        {"cells": np.array([1, 3]), "div.explicit": np.array([[10.0], [30.0]])},
    ]

    merged = _study().merge_ranks(ranks)

    np.testing.assert_array_equal(merged["div.explicit"], [[0.0], [10.0], [20.0], [30.0]])


def test_merge_ranks_rejects_cells_that_miss_a_global_id() -> None:
    ranks = [{"cells": np.array([0, 2]), "div.explicit": np.array([[0.0], [20.0]])}]

    with pytest.raises(ValueError, match="no permutation"):
        _study().merge_ranks(ranks)


def test_median_seconds_takes_the_slowest_rank_of_each_call() -> None:
    # calls of 1, 2 and 3 s on rank 0 and of 4, 0.5 and 0.5 s on rank 1: slowest 4, 2, 3
    durations = {0: (1.0, 2.0, 3.0), 1: (4.0, 0.5, 0.5)}
    spans = pd.DataFrame(
        _span(rank, call, seconds)
        for rank, calls in durations.items()
        for call, seconds in enumerate(calls)
    )

    median = _study().median_seconds(spans)

    assert median.to_dict("records") == [{"operator": "div", "form": "explicit", "seconds": 3.0}]


def _run(path: Path, ranks: int, values: str, implicit: float) -> dict[str, Any]:
    """A corrected run of *ranks* whose ``divLaplacian.implicit`` of 2 cells is *implicit*."""
    for rank, cells in enumerate(np.array_split(np.arange(2), ranks)):
        (path / "values").mkdir(parents=True, exist_ok=True)
        np.savez(
            path / "values" / f"rank{rank}.npz",
            cells=cells,
            **{"divLaplacian.implicit": np.full((len(cells), 1), implicit)},
        )
    schemes = _study().DEFAULT | {"laplacian": "Gauss linear corrected"}
    return {
        "mesh": "8",
        "backend": "Serial",
        **schemes,
        "values": values,
        "np": ranks,
        "path": path,
    }


def test_a_wrong_value_without_a_panel_is_wrong(tmp_path: Path) -> None:
    # no panel shows divLaplacian with a corrected laplacian
    study = _study()
    runs = pd.DataFrame(
        [_run(tmp_path / "serial", 1, "true", 1.0), _run(tmp_path / "np2", 2, "true", 2.0)]
    )

    difference = study.differences(runs)

    assert study.equality_table(difference).empty
    assert study.wrong_values(difference)[["operator", "form"]].to_dict("records") == [
        {"operator": "divLaplacian", "form": "implicit"}
    ]


def test_runs_without_decomposed_values_have_nothing_to_compare(tmp_path: Path) -> None:
    study = _study()
    runs = pd.DataFrame(
        [_run(tmp_path / "serial", 1, "true", 1.0), _run(tmp_path / "np2", 2, "false", 2.0)]
    )

    difference = study.differences(runs)

    assert difference.empty
    assert study.equality_table(difference).empty
    assert study.wrong_values(difference).empty
