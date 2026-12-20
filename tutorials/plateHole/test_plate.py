"""The exact solution of the plate; no solver run.

The gradient of the stress itself is tested in neofoam_fem and checked by GEMSEO's
``check_jacobian`` in gemseo-neofoam.
"""

import sys
from math import pi
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from exact import best_half_axes, peak_stress  # noqa: E402


def test_peak_stress_of_a_circle_is_kirsch_s() -> None:
    """Three times the pull along one axis, minus the pull along the other."""
    assert peak_stress(10.0, 10.0, 100.0, 50.0) == pytest.approx(250.0)


def test_best_hole_is_stretched_along_the_stronger_pull() -> None:
    width, height = best_half_axes(pi * 100.0, 100.0, 50.0)

    assert (width, height) == pytest.approx((14.1421356, 7.0710678))


def test_best_hole_has_the_same_stress_at_both_ends() -> None:
    """There the peak is the sum of the two pulls."""
    assert peak_stress(14.1421356, 7.0710678, 100.0, 50.0) == pytest.approx(150.0)
