# Acceleration

Does gravity across a density ratio of 1000 give a hydrostatic pressure and no flow?
`tiltedBox`: the spurious current and the pressure error of `incompressibleVoFNeoN` in a box
tilted against the mesh, against TwoPhaseFlow. Results: the documentation's page
`multiphase/tilted_box`.

```bash
pixi shell                               # and source OpenFOAM-v2406
python tiltedBox/study.py --smoke        # n16, Serial; without --smoke every row of runs.csv
python ../report.py acceleration/tiltedBox   # the run into the documentation's snapshot
```

- **A mesh:** a row of `tiltedBox/mesh.csv`; **a run:** a row of `runs.csv` (`smoke.csv`
  for `--smoke`).
- **Another tilt angle:** a case with rotated `blockMeshDict` vertices.
