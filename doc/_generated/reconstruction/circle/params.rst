.. list-table::
   :header-rows: 1
   :widths: 16 40 30 14

   * - Parameter
     - Meaning
     - Values
     - Smoke run
   * - Mesh
     - a row of ``mesh.csv``: the cells of the ``blockMeshDict`` blocks
     - n8, n16, n32, n64, n128, n256, n512, n1024
     - n8, n16
   * - Method
     - the interface scheme (``fvSolution``)
     - gradAlpha
     - all
   * - Executor
     - NeoN backend (``controlDict`` ``executor``)
     - Serial, CPU, GPU
     - Serial

**24 cases**, the rows of ``benchmarks/reconstruction/circle/runs.csv``; the smoke run (``--smoke``, ``smoke.csv``) has 2.
