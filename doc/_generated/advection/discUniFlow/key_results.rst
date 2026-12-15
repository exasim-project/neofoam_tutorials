.. list-table::
   :header-rows: 1
   :widths: auto

   * - CFL
     - Mesh
     - E1 (shape)
     - mass error
     - bound error
     - steps
     - wall [s] Serial / CPU / GPU
   * - CFL01
     - n10
     - 0.01607
     - 0
     - 2.883e-19
     - 100
     - 0.3 / 0.25 / 0.35
   * - CFL01
     - n20
     - 0.01094
     - 2.776e-17
     - 5.63e-19
     - 200
     - 0.4 / 0.46 / 0.56
   * - CFL01
     - n40
     - 0.01008
     - 8.327e-17
     - 1.791e-18
     - 400
     - 1.1 / 1.1 / 1.3
   * - CFL05
     - n10
     - 0.05389
     - 0
     - 0.01455
     - 20
     - 0.28 / 0.23 / 0.27
   * - CFL05
     - n20
     - 0.03252
     - 5.551e-17
     - 0.01186
     - 40
     - 0.36 / 0.38 / 0.41
   * - CFL05
     - n40
     - 0.01928
     - 5.551e-17
     - 0.008523
     - 80
     - 0.85 / 0.87 / 0.91

Rows: the Serial executor. CPU and GPU agree with it to 7e-14 (relative, in these columns; round-off values below 1e-10 left out).

All 18 cases and columns: :download:`results.csv </_generated/advection/discUniFlow/results.csv>`, changes against the previous snapshot: :download:`changes.json </_generated/advection/discUniFlow/changes.json>`.
