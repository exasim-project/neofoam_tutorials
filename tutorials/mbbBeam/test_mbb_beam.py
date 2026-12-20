"""The independent reference of the beam; no solver run."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from reference import cell_stiffness, density_filter, optimise  # noqa: E402


def test_cell_stiffness_resists_a_stretch_but_not_a_rigid_motion() -> None:
    corners = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]])
    turn = (corners @ [[0.0, 1.0], [-1.0, 0.0]]).ravel()
    # plane stress, free to contract sideways: the energy is that of Young's modulus 1
    stretch = (corners * [1.0, -0.3]).ravel()

    np.testing.assert_allclose(cell_stiffness() @ turn, 0.0, atol=1e-14)
    assert stretch @ cell_stiffness() @ stretch == pytest.approx(1.0)


def test_filter_keeps_an_even_density() -> None:
    np.testing.assert_allclose(density_filter(6, 4, 2.4) @ np.full(24, 0.5), 0.5)


def test_reference_fills_the_allowed_half_and_beats_an_even_beam() -> None:
    even, _, _ = optimise(12, 4, 1.5, fraction=1.0)
    compliance, density, _ = optimise(12, 4, 1.5)

    assert density.mean() == pytest.approx(0.5, abs=1e-3)
    assert even < compliance < even / 0.5**3
