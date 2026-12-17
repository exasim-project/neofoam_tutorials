# Performance of the operators

How fast are the operators of the solver `incompressibleFluidNeoN`, compared with OpenFOAM? The
results, and the NeoFOAM and NeoN branches they were measured with, are on the documentation's
performance pages (`doc/performance/`).

```bash
pixi shell                        # and source OpenFOAM-v2406
python operators/study.py         # single terms: div, laplacian, grad, ddt
python equations/study.py         # assembly of the momentum, pressure, k and omega equations
python fieldOperations/study.py   # rAU and HbyA, fluxes, velocity update
python report.py                  # the charts of the documentation pages
```

No solver runs: the programs create their input fields from formulas and call every operator
several times; the time is the median. `report.py` stops if a result is not OpenFOAM's.

- **Mesh sizes:** `mesh.csv`, and the rows of a topic's `runs.csv`.
- **MPI ranks:** `operators/parallel.csv` runs the operators decomposed on `np` ranks (and
  `threads` per rank for `CPU`); `study.py` stops when the values of the ranks are not the serial
  ones, unless the panel is in `KNOWN_FAILURES`.
- **A new operator:** an entry in `BLOCKS` of the test program
  (`src/neofoam_tutorials/solvers/*_benchmark.py`) and a row in `blocks.csv` with its calls per
  time step; a new input goes into `block_inputs.py`.
- **`blocks.csv`** lists every NeoN call of the solver; `test_blocks.py` fails when the solver
  has one that is not listed.
