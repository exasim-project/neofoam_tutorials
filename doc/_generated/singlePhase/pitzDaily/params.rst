.. list-table::
   :header-rows: 1
   :widths: 16 40 30 14

   * - Parameter
     - Meaning
     - Values
     - Smoke run
   * - Mesh
     - a row of ``mesh.csv``: the cells of the ``blockMeshDict`` blocks; ``tutorial`` is OpenFOAM's mesh (12 225 cells), ``coarse`` halves every block (3 122 cells)
     - coarse, tutorial
     - coarse
   * - Executor
     - NeoN backend (``controlDict`` ``executor``)
     - Serial, CPU, GPU
     - Serial

**6 cases**, the rows of ``benchmarks/singlePhase/pitzDaily/runs.csv``; the smoke run (``--smoke``, ``smoke.csv``) has 1.
