"""OpenFOAM's ``setAlphaFieldDict`` for NeoFOAM's ``setAlphaField`` tool, which runs a script."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from foamlib import FoamFile

from ..foam import Array
from ..shapes import Cylinder, Sphere

_DICT = Path("system") / "setAlphaFieldDict"


def _shape(spec: Any) -> Cylinder | Sphere:
    """The implicit function of a ``setAlphaFieldDict`` (its entries as foamlib reads them)."""
    if spec.get("invert", False):
        raise ValueError(f"{_DICT}: invert true is not supported")
    origin = _point(spec["origin"])
    if spec["type"] == "sphere":
        return Sphere(origin=origin, radius=float(spec["radius"]))
    if spec["type"] == "cylinder":
        direction = _point(spec["direction"])
        return Cylinder(origin=origin, radius=float(spec["radius"]), direction=direction)
    raise ValueError(f"{_DICT}: type {spec['type']!r} is not cylinder or sphere")


def _point(value: Any) -> tuple[float, float, float]:
    x, y, z = (float(c) for c in value)
    return (x, y, z)


def level_set(spec: Any, points: Array) -> Array:
    """The shape's values at ``points``: positive inside, zero on its surface.

    ``spec`` is a ``setAlphaFieldDict`` as foamlib reads it (``type`` cylinder or sphere,
    ``invert false``); use :func:`set_alpha` to cut a mesh with it. Reads no file::

        values = level_set(FoamFile("system/setAlphaFieldDict"), points)
    """
    return _shape(spec).value(points)


def set_alpha(mesh: Any) -> dict[str, Any]:
    """NeoFOAM's ``set_alpha``: ``{field: volume fractions}`` of the case's dict.

    Cuts the cells at the dict's level set with NeoFOAM's ``cutCellIso``. NeoFOAM's tool
    runs it from the case, so ``system/setAlphaFieldDict`` is read relative to the working
    directory. A case that keeps OpenFOAM's dict re-exports it::

        # system/setAlphaField.py
        from neofoam_tutorials.tools.set_alpha_dict import set_alpha  # noqa: F401
    """
    from neofoam.preprocess import iso_volume_fractions

    spec = FoamFile(_DICT)
    values = level_set(spec, np.asarray(mesh.points(), dtype=float))
    return {str(spec["field"]): iso_volume_fractions(mesh, values)}
