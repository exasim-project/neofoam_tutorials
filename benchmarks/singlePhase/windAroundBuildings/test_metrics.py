"""The windAroundBuildings benchmark's sampling (``metrics.py``) on a synthetic cell column.

The cells are a column of 2 m cubes above the station with a building in its lowest 20 m
(no cells there): the heights inside the building have no cell, the others their nearest.
The box mean weights the cells by volume.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import numpy as np

WIND = Path(__file__).resolve().parent


def _metrics(folder: Path) -> Any:
    spec = importlib.util.spec_from_file_location(f"{folder.name}_metrics", folder / "metrics.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_wind_profile_has_no_cell_inside_a_building() -> None:
    metrics = _metrics(WIND)
    z = np.arange(20.5, 120.0, 2.0)  # cell centres above a 19.5 m high building
    centres = np.column_stack([np.zeros_like(z), np.zeros_like(z), z])

    cells = metrics.nearest_cells(centres, np.full(len(z), 8.0), 0.0, 0.0)

    heights = metrics.HEIGHTS
    # below 18.5 m the nearest cell (20.5 m) is farther than its 2 m size
    assert (cells[heights < 18.5] == -1).all()
    np.testing.assert_allclose(centres[cells[heights > 19], 2], heights[heights > 19] + 0.5)


def test_wind_box_mean_weights_the_cells_by_volume() -> None:
    metrics = _metrics(WIND)
    centres = np.array([[1.0, 1.0, 1.0], [2.0, 2.0, 2.0], [50.0, 50.0, 50.0]])

    mean = metrics.box_mean(
        centres, np.array([1.0, 3.0, 5.0]), np.array([4.0, 8.0, 100.0]), ((0, 0, 0), (10, 10, 10))
    )

    assert mean == 7.0  # (1 * 4 + 3 * 8) / 4; the third cell is outside the box
