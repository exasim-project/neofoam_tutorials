.. list-table::
   :header-rows: 1
   :widths: 16 40 30 14

   * - Parameter
     - Meaning
     - Values
     - Smoke run
   * - Mesh
     - a row of ``mesh.csv``: the cells of the ``blockMeshDict`` blocks
     - n100x60
     - all
   * - Method
     - the interface scheme (``fvSolution``)
     - isoAdvector, MULES
     - all
   * - Executor
     - NeoN backend (``controlDict`` ``executor``)
     - Serial, CPU, GPU
     - Serial

**6 cases**, the rows of ``benchmarks/advection/discUniFlowTestsuite/runs.csv``; the smoke run (``--smoke``, ``smoke.csv``) has 2.
