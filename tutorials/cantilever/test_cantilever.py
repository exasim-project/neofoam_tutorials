"""The independent reference of the cantilever; no solver run."""

import sys
from itertools import product
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from reference_3d import Cantilever, cube_stiffness, optimise  # noqa: E402

COUNTS, RADIUS = (8, 4, 2), 1.5


def test_cube_stiffness_resists_a_stretch_but_not_a_rigid_motion() -> None:
    corners = np.array([(x, y, z) for z, y, x in product((0.0, 1.0), repeat=3)])
    turn = (corners @ [[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 0.0]]).ravel()
    # free to contract sideways: the energy is that of Young's modulus 1
    stretch = (corners * [1.0, -0.3, -0.3]).ravel()

    np.testing.assert_allclose(cube_stiffness(1.0) @ turn, 0.0, atol=1e-14)
    assert stretch @ cube_stiffness(1.0) @ stretch == pytest.approx(1.0)


def test_slope_is_that_of_the_compliance() -> None:
    model = Cantilever(COUNTS, RADIUS)
    density = np.random.default_rng(1).uniform(0.3, 0.9, 64)
    direction = np.random.default_rng(2).normal(size=64)
    step = 1e-5 * direction

    _, slope = model.solve(density)
    change = model.solve(density + step)[0] - model.solve(density - step)[0]

    assert slope @ direction == pytest.approx(change / 2e-5, rel=1e-5)


def test_reference_fills_the_allowed_fifth_and_beats_an_even_cantilever() -> None:
    model = Cantilever(COUNTS, RADIUS)
    even, _ = model.solve(np.full(64, 0.2))
    compliance, density, _ = optimise(model, 0.2, 60)

    assert (model.filter @ density).mean() == pytest.approx(0.2, abs=1e-3)
    assert compliance < even / 2
