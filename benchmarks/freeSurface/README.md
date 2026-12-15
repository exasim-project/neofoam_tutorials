# Free surface

Does a collapsing water column spread as in the experiment? `damBreak`: the surge front of
`incompressibleVoFNeoN` against Martin & Moyce (1952) and interFoam, with a fixed and an
adaptive time step. Results: the documentation's page `multiphase/dam_break`.

```bash
pixi shell                               # and source OpenFOAM-v2406
python damBreak/study.py --smoke         # x1, adaptive, Serial
python ../report.py freeSurface/damBreak # the run into the documentation's snapshot
```

- **A mesh:** a row of `damBreak/mesh.csv`, the cells of the tutorial's blocks (left of the
  obstacle, the obstacle, right of it; below and above its top).
- **A run:** a row of `runs.csv` (`smoke.csv` for `--smoke`): mesh, `adjustTimeStep`,
  executor.
