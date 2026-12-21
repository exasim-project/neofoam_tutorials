"""Inglis' solution for an elliptical hole in an infinite plate under tension along both axes."""

from __future__ import annotations

from math import pi, sqrt


def peak_stress(width: float, height: float, pull_x: float, pull_y: float) -> float:
    """The highest stress, at an end of the half axes *width* (along x) or *height* (along y)."""
    end_of_width = pull_y * (1 + 2 * width / height) - pull_x
    end_of_height = pull_x * (1 + 2 * height / width) - pull_y
    return max(end_of_width, end_of_height)


def best_half_axes(area: float, pull_x: float, pull_y: float) -> tuple[float, float]:
    """The half axes of the hole of *area* with the lowest peak: their ratio is the pulls'.

    The stress is then the same all along the hole, *pull_x* + *pull_y*.
    """
    ratio = pull_x / pull_y
    return sqrt(area * ratio / pi), sqrt(area / ratio / pi)
