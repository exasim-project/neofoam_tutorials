"""The cantilever solved without NeoFOAM and GEMSEO, to compare the tutorial with.

NumPy and SciPy only: trilinear cubes, the density filter and the optimality criteria of Andreassen
et al. (2011), in 3D. Young's modulus, the load and the height are 1, as for the tutorial's
dimensionless compliance. A direct solver, so only for a coarse mesh.

    python tutorials/cantilever/reference_3d.py      # writes reference.json, a few minutes
"""

from __future__ import annotations

import json
from itertools import product
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix, csr_matrix, diags
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

POISSON, PENALTY, SOFTEST = 0.3, 3.0, 1e-9


def cube_stiffness(size: float) -> np.ndarray:
    """The stiffness of a trilinear cube of edge *size*, corners numbered x first, then y, z."""
    corners = np.array([(x, y, z) for z, y, x in product((-1, 1), repeat=3)])
    shear = (1 - 2 * POISSON) / 2
    elastic = np.diag([1 - 2 * POISSON] * 3 + [shear] * 3)
    elastic[:3, :3] += POISSON
    elastic /= (1 + POISSON) * (1 - 2 * POISSON)
    stiffness = np.zeros((24, 24))
    for point in product((-1 / np.sqrt(3), 1 / np.sqrt(3)), repeat=3):
        factors = 1 + corners * point
        slope = np.stack(
            [corners[:, i] * np.delete(factors, i, axis=1).prod(axis=1) / 4 for i in range(3)]
        )
        strain = np.zeros((6, 24))
        for i in range(3):
            strain[i, i::3] = slope[i]
        for row, (i, j) in enumerate([(0, 1), (1, 2), (2, 0)], start=3):
            strain[row, i::3], strain[row, j::3] = slope[j], slope[i]
        stiffness += strain.T @ elastic @ strain / 8
    return stiffness * size


class Cantilever:
    """Half the cantilever with *counts* cubes along x, y and z; cells numbered x first."""

    def __init__(self, counts: tuple[int, int, int], radius: float) -> None:
        along, up, deep = counts
        size = 1.0 / up
        node = np.arange((along + 1) * (up + 1) * (deep + 1))
        node = node.reshape(deep + 1, up + 1, along + 1)
        corners = [
            node[z : z + deep, y : y + up, x : x + along].ravel()
            for z, y, x in product((0, 1), repeat=3)
        ]
        self._dofs = (3 * np.stack(corners, axis=-1)[:, :, None] + [0, 1, 2]).reshape(-1, 24)
        self._stiffness = cube_stiffness(size)
        self._rows = np.repeat(self._dofs, 24, axis=1).ravel()
        self._columns = np.tile(self._dofs, 24).ravel()
        self._load = np.zeros(3 * node.size)
        for y in (0, 1):  # on the lowest row of cells, evenly
            share = np.full(deep + 1, 1.0 / deep)
            share[[0, -1]] /= 2
            self._load[3 * node[:, y, -1] + 1] = -share / 2
        wall = (3 * node[:, :, 0].ravel()[:, None] + [0, 1, 2]).ravel()
        fixed = np.concatenate([wall, 3 * node[0].ravel() + 2])
        self._free = np.setdiff1d(np.arange(self._load.size), fixed)
        z, y, x = (
            axis.ravel() for axis in np.meshgrid(*map(np.arange, (deep, up, along)), indexing="ij")
        )
        #: the cells' centres
        self.centres = (np.stack([x, y, z], axis=1) + 0.5) * size
        self.filter = _density_filter(self.centres, radius * size)

    def solve(self, density: np.ndarray) -> tuple[float, np.ndarray]:
        """The compliance at *density* and its derivative by it."""
        filtered = self.filter @ density
        scale = SOFTEST + filtered**PENALTY * (1 - SOFTEST)
        values = (scale[:, None] * self._stiffness.ravel()).ravel()
        matrix = coo_matrix((values, (self._rows, self._columns))).tocsc()
        moved = np.zeros_like(self._load)
        free = self._free
        moved[free] = spsolve(matrix[free][:, free], self._load[free])
        cell = moved[self._dofs]
        energy = np.einsum("ci,ij,cj->c", cell, self._stiffness, cell)
        slope = PENALTY * filtered ** (PENALTY - 1) * (1 - SOFTEST) * energy
        return float(scale @ energy), -(self.filter.T @ slope)


def _density_filter(centres: np.ndarray, radius: float) -> csr_matrix:
    tree = cKDTree(centres)
    pairs = tree.sparse_distance_matrix(tree, radius, output_type="ndarray")
    weight = csr_matrix((radius - pairs["v"], (pairs["i"], pairs["j"])))
    return csr_matrix(diags(1 / np.asarray(weight.sum(axis=1)).ravel()) @ weight)


def optimise(model: Cantilever, fraction: float, solves: int) -> tuple[float, np.ndarray, int]:
    """The lowest compliance, its densities and the number of solves, at most *solves*."""
    density = np.full(len(model.centres), fraction)
    size = model.filter.T @ np.ones_like(density)
    for done in range(1, solves + 1):  # noqa: B007
        compliance, slope = model.solve(density)
        low, high = 0.0, 1e9
        while high - low > 1e-4 * (low + high):  # the multiplier that keeps the volume
            middle = (low + high) / 2
            new = density * np.sqrt(-slope / size / middle)
            new = np.clip(new, np.maximum(0, density - 0.2), np.minimum(1, density + 0.2))
            low, high = (middle, high) if (model.filter @ new).mean() > fraction else (low, middle)
        change, used, density = abs(new - density).max(), density, new
        if change < 0.01:
            break
    return compliance, used, done


if __name__ == "__main__":
    from cantilever import FRACTION, RADIUS
    from mesh import cells

    up = 16
    compliance, _, done = optimise(Cantilever(cells(up), RADIUS), FRACTION, 100)
    path = Path(__file__).with_name("reference.json")
    path.write_text(
        json.dumps({str(up): {"compliance": compliance, "solves": done}}, indent=2) + "\n"
    )
    print(path.read_text())
