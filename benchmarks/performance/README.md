# Performance of the operators

How fast are the operators of the solver `incompressibleFluidNeoN`, compared with OpenFOAM? The
results are on the documentation's performance page (`doc/performance.rst`).

```bash
pixi shell                        # and source OpenFOAM-v2406
python equations/study.py         # assembly of the momentum and the pressure equation
python fieldOperations/study.py   # rAU and HbyA, fluxes, velocity update
python report.py                  # the charts and the table of the documentation page
```

Not on the page:

```bash
python operators/study.py         # single terms (div, laplacian, grad, ddt): time and error
python linearSolvers/study.py     # solution of the pressure equation
```

No solver runs: every program creates its input fields from a formula and calls each operator 13
times; the time is the median without the first 3 calls. Every program is started 3 times. The
results of all backends are compared; `report.py` stops if one is not OpenFOAM's.

- **Mesh sizes:** `mesh.csv`, and the rows of a topic's `runs.csv`.
- **A new operator:** an entry in `BLOCKS` of the test program
  (`src/neofoam_tutorials/solvers/*_benchmark.py`) and a row in `blocks.csv` with its calls per
  time step; a new input goes into `block_inputs.py`.
- **`blocks.csv`** lists every NeoN call of the solver; `test_blocks.py` fails when the solver
  has one that is not listed.
