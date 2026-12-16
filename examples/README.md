# Examples

Showcase runs of NeoFOAM. Unlike `benchmarks/`, they carry no reference data: they show
what the solver can run.

| Example | What it shows | Mesh |
|---|---|---|
| [windAroundBuildings](windAroundBuildings/) | wind around a block of buildings, k-ε, SIMPLE (OpenFOAM's windAroundBuildings) | 185k cells, snappyHexMesh |
| [motorBike](motorBike/) | a motorbike and rider, k-ω SST, SIMPLEC (OpenFOAM's motorBike) | 351k cells, snappyHexMesh |

## Layout

```
examples/NAME/README.md   what the example shows, its settings and cost
examples/NAME/case/       the OpenFOAM case; Allrun meshes and runs it, Allclean resets it
```

Run a copy of the case with OpenFOAM v2406 sourced and NeoFOAM installed (`pixi run
install-neofoam`): `cp -r examples/NAME/case /tmp/NAME && /tmp/NAME/Allrun`.
