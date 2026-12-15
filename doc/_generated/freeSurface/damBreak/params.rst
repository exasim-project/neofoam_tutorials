.. list-table::
   :header-rows: 1
   :widths: 16 40 30 14

   * - Parameter
     - Meaning
     - Values
     - Smoke run
   * - Mesh
     - a row of ``mesh.csv``: the cells of the ``blockMeshDict`` blocks; ``x1`` is OpenFOAM's tutorial mesh (2 268 cells), ``x2`` doubles every block (9 072 cells)
     - x1, x2
     - x1
   * - Time step (``adjustTimeStep``)
     - fixed ``deltaT`` or adaptive (``maxCo``, ``maxAlphaCo``); no: ``deltaT`` 1e-3; yes: ``maxCo`` = ``maxAlphaCo`` = 1
     - yes, no
     - yes
   * - Executor
     - NeoN backend (``controlDict`` ``executor``)
     - Serial, CPU, GPU
     - Serial

**12 cases**, the rows of ``benchmarks/freeSurface/damBreak/runs.csv``; the smoke run (``--smoke``, ``smoke.csv``) has 1.
