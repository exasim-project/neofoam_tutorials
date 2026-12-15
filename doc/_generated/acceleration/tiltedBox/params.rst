.. list-table::
   :header-rows: 1
   :widths: 16 40 30 14

   * - Parameter
     - Meaning
     - Values
     - Smoke run
   * - Mesh
     - a row of ``mesh.csv``: the cells of the ``blockMeshDict`` blocks
     - n16, n32, n64
     - n16
   * - Executor
     - NeoN backend (``controlDict`` ``executor``)
     - Serial, CPU, GPU
     - Serial

**9 cases**, the rows of ``benchmarks/acceleration/tiltedBox/runs.csv``; the smoke run (``--smoke``, ``smoke.csv``) has 1.
