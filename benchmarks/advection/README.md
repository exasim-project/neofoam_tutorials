# Advection

How accurately is a sharp interface carried by a uniform flow? A disc is advected by
TwoPhaseFlow's `advectorVoF` on NeoFOAM (NeoN isoAdvector, NeoN MULES): `discUniFlow`
against numufoam over mesh and CFL, `discUniFlowTestsuite` against TwoPhaseFlow's stored
runs. Results: the documentation's pages `multiphase/disc_uni_flow*`.

```bash
pixi shell                                              # and source OpenFOAM-v2406
python discUniFlow/study.py --smoke                     # n10, CFL 0.1, Serial, both methods
python discUniFlow/study.py --where method=MULES -j 8   # the rows of one method
python discUniFlowTestsuite/study.py
python ../report.py advection/discUniFlow               # the run into the snapshot
```

- **A mesh:** a row of `mesh.csv` (numufoam's n80 ... n320 are there); **a run:** a row of
  `runs.csv` (`smoke.csv` for `--smoke`): its mesh, `maxAlphaCo`, method, executor.
- **A new method:** register the scheme with NeoFOAM (a `neofoam.plugins` entry point)
  and add rows with it to `runs.csv`.
