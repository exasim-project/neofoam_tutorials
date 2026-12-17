# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 NeoFOAM authors

"""The error of ``operatorBenchmark`` over MPI ranks, from the ranks' parts, without MPI."""

from __future__ import annotations

import numpy as np

from neofoam_tutorials.solvers.operator_benchmark import ErrorPart, reduce_errors


def test_reduce_errors_is_the_error_of_all_cells_together() -> None:
    # cell errors 1, 2 on rank 0 and 2 on rank 1: L2 = sqrt((1 + 4 + 4) / 3), max 2
    parts = [ErrorPart(cells=2, squares=5.0, maximum=2.0), ErrorPart(1, 4.0, 2.0)]

    cells, l2, maximum = reduce_errors(parts)

    assert (cells, maximum) == (3, 2.0)
    np.testing.assert_allclose(l2, np.sqrt(3.0), rtol=1e-15)
