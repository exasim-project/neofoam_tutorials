.. list-table::
   :header-rows: 1
   :widths: 16 40 30 14

   * - Parameter
     - Meaning
     - Values
     - Smoke run
   * - Mesh
     - a row of ``mesh.csv``: the cells of the ``blockMeshDict`` blocks
     - n10, n20, n40
     - n10
   * - CFL (``maxAlphaCo``)
     - interface Courant number; sets the fixed dt
     - 0.1, 0.5
     - 0.1
   * - Method
     - the interface scheme (``fvSolution``)
     - isoAdvector, MULES
     - all
   * - Executor
     - NeoN backend (``controlDict`` ``executor``)
     - Serial, CPU, GPU
     - Serial

**36 cases**, the rows of ``benchmarks/advection/discUniFlow/runs.csv``; the smoke run (``--smoke``, ``smoke.csv``) has 2.
