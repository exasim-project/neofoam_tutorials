# Surface tension

Does a drop at rest stay at rest? `staticDrop`: the parasitic currents of the CSF surface
tension of `incompressibleVoFNeoN` and the Laplace pressure jump against sigma/R and
interFoam. Results: the documentation's page `multiphase/static_drop`.

```bash
pixi shell                                     # and source OpenFOAM-v2406
python staticDrop/study.py --smoke             # n20, Serial
python ../report.py surfaceTension/staticDrop  # the run into the documentation's snapshot
```

- **A mesh:** a row of `staticDrop/mesh.csv`; a finer mesh than n80 needs a smaller
  `deltaT` (the capillary limit). **A run:** a row of `runs.csv` (`smoke.csv` for `--smoke`).
