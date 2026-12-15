.. list-table::
   :header-rows: 1
   :widths: auto

   * - E1 (shape)
     - mass error
     - bound error
     - steps
     - wall [s] Serial / CPU / GPU
   * - 0.03037
     - 1.11e-16
     - 3.675e-19
     - 1200
     - 5 / 5.1 / 3.1

Rows: the Serial executor. CPU and GPU agree with it to 1e-15 (relative, in these columns; round-off values below 1e-10 left out).

All 3 cases and columns: :download:`results.csv </_generated/advection/discUniFlowTestsuite/results.csv>`, changes against the previous snapshot: :download:`changes.json </_generated/advection/discUniFlowTestsuite/changes.json>`.
