"""The motorBike benchmark's force integration (``metrics.py``) on a single cube cell.

A unit cube whose six faces all count as the bike: the pressure force of a uniform ``p`` on a
closed surface vanishes, one face carries ``p`` times its area vector, and a uniform ``U``
along x shears the four faces parallel to it with ``nuEff U / (n . d)``, d = 0.5 from the
cube's centre to a face.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from neofoam_tutorials.foam import PolyMesh

MOTOR_BIKE = Path(__file__).resolve().parent
# the unit cube's corners and its faces, numbered so their area vectors point out of the cube
POINTS = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]
FACES = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (3, 7, 6, 2), (0, 4, 7, 3), (1, 2, 6, 5)]


def _metrics(folder: Path) -> Any:
    spec = importlib.util.spec_from_file_location(f"{folder.name}_metrics", folder / "metrics.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _cube() -> PolyMesh:
    return PolyMesh(
        points=np.array(POINTS, dtype=float),
        faces=[np.array(face, dtype=np.int64) for face in FACES],
        owner=np.zeros(len(FACES), dtype=np.int64),
        neighbour=np.zeros(0, dtype=np.int64),
    )


@pytest.mark.parametrize(
    ("faces", "expected"),
    [(range(6), (0.0, 0.0, 0.0)), ([0], (0.0, 0.0, -3.0))],  # closed surface; the bottom face
)
def test_motor_bike_pressure_force_is_p_times_the_area_vectors(faces: Any, expected: Any) -> None:
    metrics = _metrics(MOTOR_BIKE)
    faces = np.array(list(faces))

    pressure, _ = metrics.forces(_cube(), faces, np.array([3.0]), np.zeros((1, 3)), np.zeros(6))

    np.testing.assert_allclose(pressure, expected, atol=1e-12, err_msg="cube, p = 3")


@pytest.mark.parametrize("nut_over_nu", [0.0, 1.0])
def test_motor_bike_viscous_force_shears_the_faces_along_the_flow(nut_over_nu: float) -> None:
    metrics = _metrics(MOTOR_BIKE)
    nut = np.full(6, nut_over_nu * metrics.NU)

    _, viscous = metrics.forces(_cube(), np.arange(6), np.zeros(1), np.array([[1.0, 0, 0]]), nut)

    # four faces parallel to U, each |Sf| = 1 at n . d = 0.5
    expected = 8 * metrics.NU * (1 + nut_over_nu)
    np.testing.assert_allclose(viscous, (expected, 0, 0), rtol=1e-12, err_msg="cube, U = (1 0 0)")
