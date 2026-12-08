"""The cell count of an OpenFOAM mesh (``foam.PolyMesh``) from its owner and neighbour lists.

The count needs only the face addressing, so the meshes are the lists alone: the last cell
of a snapped mesh can be surrounded by internal faces it never owns.
"""

from __future__ import annotations

import numpy as np
import pytest

from neofoam_tutorials.foam import PolyMesh


@pytest.mark.parametrize(
    ("owner", "neighbour", "expected"),
    [
        ([0, 0, 1, 1, 2, 2], [1, 2], 3),  # every cell owns a boundary face
        ([0, 1, 0, 1], [2, 2], 3),  # cell 2 is only a neighbour
    ],
)
def test_n_cells_counts_cells_that_are_only_neighbours(
    owner: list[int], neighbour: list[int], expected: int
) -> None:
    mesh = PolyMesh(
        points=np.zeros((0, 3)),
        faces=[],
        owner=np.array(owner, dtype=np.int64),
        neighbour=np.array(neighbour, dtype=np.int64),
    )

    assert mesh.n_cells == expected
