# Reconstruction

How far from the exact interface are the PLIC planes reconstructed from the volume
fraction alone? `circle`: TwoPhaseFlow's `reconstructInterface` on NeoFOAM, 10 random
circles per mesh, against TwoPhaseFlow. Results: the documentation's page
`multiphase/circle`.

```bash
pixi shell                                   # and source OpenFOAM-v2406
python circle/study.py --smoke               # n8 and n16, Serial
python ../report.py reconstruction/circle    # the run into the documentation's snapshot
```

- **A mesh:** a row of `circle/mesh.csv`; **a run:** a row of `runs.csv` (`smoke.csv` for
  `--smoke`).
- **A new method:** register the reconstruction scheme with NeoFOAM (a `neofoam.plugins`
  entry point) and add rows with it to `runs.csv`.
