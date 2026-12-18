# Single phase

Does NeoFOAM's `incompressibleFluidNeoN` reproduce the classic laminar and turbulent
references? `cavity`: the lid-driven cavity at Re = 100 against Ghia et al. (1982) and
icoFoam; `pitzDaily`: the backward-facing step (k-epsilon, SIMPLE) against simpleFoam and the
measured reattachment length. Results: the documentation's pages `single_phase/*`.

```bash
pixi shell                                  # and source OpenFOAM-v2406
python cavity/study.py --smoke              # n20, Serial; without --smoke every row of runs.csv
python pitzDaily/study.py --smoke           # the coarse mesh, Serial
python ../report.py singlePhase/cavity      # the run into the documentation's snapshot
```

- **A mesh:** a row of `mesh.csv` (cavity: cells per side; pitzDaily: the cells of the
  tutorial's five blocks, `fine` is there); **a run:** a row of `runs.csv` (`smoke.csv`
  for `--smoke`).
