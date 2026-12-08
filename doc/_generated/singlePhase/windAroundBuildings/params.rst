.. list-table::
   :header-rows: 1
   :widths: 16 40 30 14

   * - Parameter
     - Meaning
     - Values
     - Smoke run
   * - Mesh
     - cells per direction (``blockMeshDict`` blocks); the background mesh snappyHexMesh refines around the buildings; ``tutorial`` is OpenFOAM's (185 279 cells), ``coarse`` about halves it per direction (34 100 cells)
     - 13 × 10 × 5, 25 × 20 × 10
     - 13 × 10 × 5
   * - Executor
     - NeoN backend (``controlDict`` ``executor``)
     - Serial, CPU (OpenMP), GPU (CUDA)
     - Serial

**6 cases** (2 × 3); the smoke run (``--smoke``) has 1. The raw payloads are in ``benchmarks/singlePhase/windAroundBuildings/benchmark.yaml``.
