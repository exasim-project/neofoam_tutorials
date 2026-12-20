"""Change dimensions of a FreeCAD file without its window and export a part.

    python freecad_part.py IN.FCStd PART OUT.step NAME=VALUE ...

Runs in an environment with FreeCAD; geometry.py starts it. The file's sheet has the names in
column A and the values in column B.
"""

from __future__ import annotations

import sys

import FreeCAD
import Part  # noqa: F401  registers the shapes


def main(source: str, name: str, target: str, *values: str) -> None:
    document = FreeCAD.openDocument(source)
    sheet = next(item for item in document.Objects if item.TypeId == "Spreadsheet::Sheet")
    rows = {sheet.getContents(c).lstrip("'"): c[1:] for c in sheet.getUsedCells() if c[0] == "A"}
    for value in values:
        key, number = value.split("=")
        sheet.set(f"B{rows[key]}", number)
    document.recompute()
    shape = next(item for item in document.Objects if item.Label == name).Shape
    if not shape.isValid() or len(shape.Solids) != 1:
        sys.exit(f"{' '.join(values)} gives no single valid solid")
    shape.exportStep(target)
    print(f"volume {shape.Volume!r}")


main(*sys.argv[1:])
