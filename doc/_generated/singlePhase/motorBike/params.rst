.. list-table::
   :header-rows: 1
   :widths: 16 40 30 14

   * - Parameter
     - Meaning
     - Values
     - Smoke run
   * - Mesh
     - snappyHexMesh refinement levels (``snappyHexMeshDict``); ``tutorial`` is OpenFOAM's mesh (351 398 cells), ``coarse`` one level less on the bike and in the refinement box (66 123 cells)
     - surface (4 5), box ((1e15 3)), the case's
     - surface (4 5), box ((1e15 3))
   * - Executor
     - NeoN backend (``controlDict`` ``executor``)
     - Serial, CPU (OpenMP), GPU (CUDA)
     - Serial

**6 cases** (2 × 3); the smoke run (``--smoke``) has 1. The raw payloads are in ``benchmarks/singlePhase/motorBike/benchmark.yaml``.
