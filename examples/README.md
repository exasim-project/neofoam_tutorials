# Examples

Showcase runs of [NeoFOAM-cpp](https://github.com/exasim-project/NeoFOAM-cpp)'s solvers. Unlike `benchmarks/`, they carry no reference data: they show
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

They need no Python and no pixi environment: OpenFOAM sourced and NeoFOAM-cpp's solvers on
the `PATH` (its `build/<preset>/bin`). Run a copy of the case, as `Allrun` writes the mesh
and the results into it:

```bash
export PATH=/path/to/NeoFOAM-cpp/build/production/bin:$PATH
cp -r examples/NAME/case /tmp/NAME && /tmp/NAME/Allrun
```

`Allrun` runs the solver named by `application` in `system/controlDict`
(`neoSimpleFoam`), on the executor named by `executor`.
