"""The MBB beam solved without NeoFOAM and GEMSEO, to compare the tutorial with.

A NumPy version of the method in Andreassen et al., "Efficient topology optimization in MATLAB
using 88 lines of code" (2011), with its density filter and optimality criteria. Lengths are in
cells; Young's modulus, thickness and load are 1, so the compliance has no unit.

    python tutorials/mbbBeam/reference.py      # writes reference.json, about a minute
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix, csr_matrix
from scipy.sparse.linalg import spsolve

POISSON, PENALTY, SOFTEST = 0.3, 3.0, 1e-9


def cell_stiffness() -> np.ndarray:
    """The plane stress stiffness of a square bilinear cell (nodes counter-clockwise)."""
    gauss = np.array([-1.0, 1.0]) / np.sqrt(3.0)
    elastic = np.array([[1, POISSON, 0], [POISSON, 1, 0], [0, 0, (1 - POISSON) / 2]])
    corners = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]])
    stiffness = np.zeros((8, 8))
    for x in gauss:
        for y in gauss:
            by_x = corners[:, 0] * (1 + corners[:, 1] * y) / 2
            by_y = corners[:, 1] * (1 + corners[:, 0] * x) / 2
            strain = np.zeros((3, 8))
            strain[0, ::2], strain[1, 1::2] = by_x, by_y
            strain[2, ::2], strain[2, 1::2] = by_y, by_x
            stiffness += strain.T @ elastic @ strain / 4
    return stiffness / (1 - POISSON**2)


def density_filter(across: int, up: int, radius: float) -> csr_matrix:
    """The cone-shaped average over the cells within *radius*."""
    x, y = (axis.ravel() for axis in np.meshgrid(np.arange(across), np.arange(up)))
    distance = np.hypot(x[:, None] - x, y[:, None] - y)
    weight = csr_matrix(np.maximum(0.0, radius - distance))
    return csr_matrix(weight.multiply(1 / weight.sum(axis=1)))


def optimise(
    across: int, up: int, radius: float, fraction: float = 0.5, point_load: bool = False
) -> tuple[float, np.ndarray, int]:
    """The lowest compliance, its filtered densities (rows from the bottom) and the solves.

    The load and the roller act on an edge of one cell, as in the tutorial; *point_load* puts
    them on a single node, as in the paper."""
    node = np.arange((across + 1) * (up + 1)).reshape(up + 1, across + 1)
    cells = np.stack([node[:-1, :-1], node[:-1, 1:], node[1:, 1:], node[1:, :-1]], axis=-1)
    dofs = (2 * cells.reshape(-1, 4)[:, :, None] + [0, 1]).reshape(-1, 8)
    load = np.zeros(2 * node.size)
    loaded, rolled = ([1.0], 1) if point_load else ([0.5, 0.5], 2)
    load[2 * node[-1, : len(loaded)] + 1] = np.negative(loaded)
    fixed = np.concatenate([2 * node[:, 0], 2 * node[0, -rolled:] + 1])
    free = np.setdiff1d(np.arange(load.size), fixed)
    stiffness = cell_stiffness()
    average = density_filter(across, up, radius)
    density = np.full(across * up, fraction)
    rows, columns = np.repeat(dofs, 8, axis=1).ravel(), np.tile(dofs, 8).ravel()
    for solves in range(1, 2001):
        filtered = average @ density
        scale = SOFTEST + filtered**PENALTY * (1 - SOFTEST)
        matrix = coo_matrix(((scale[:, None] * stiffness.ravel()).ravel(), (rows, columns))).tocsc()
        displacement = np.zeros_like(load)
        displacement[free] = spsolve(matrix[free][:, free], load[free])
        energy = np.einsum("ci,ij,cj->c", displacement[dofs], stiffness, displacement[dofs])
        compliance = float(scale @ energy)
        slope = average.T @ (PENALTY * filtered ** (PENALTY - 1) * (1 - SOFTEST) * energy)
        new = _update(density, slope, average, fraction)
        change, density = abs(new - density).max(), new
        if change < 0.01:
            break
    return compliance, filtered.reshape(up, across), solves


def _update(
    density: np.ndarray, slope: np.ndarray, average: csr_matrix, fraction: float
) -> np.ndarray:
    """The optimality criteria: the bisection finds the multiplier that keeps the volume."""
    size = average.T @ np.ones_like(density)
    low, high = 0.0, 1e9
    while high - low > 1e-3 * (low + high):
        middle = (low + high) / 2
        new = density * np.sqrt(slope / size / middle)
        new = np.clip(new, np.maximum(0, density - 0.2), np.minimum(1, density + 0.2))
        low, high = (middle, high) if (average @ new).mean() > fraction else (low, middle)
    return new


if __name__ == "__main__":
    table = {}
    for across, up in [(60, 20), (150, 50)]:
        compliance, _, solves = optimise(across, up, 0.04 * across)
        table[f"{across}x{up}"] = {"compliance": compliance, "solves": solves}
    path = Path(__file__).with_name("reference.json")
    path.write_text(json.dumps(table, indent=2) + "\n")
    print(path.read_text())
