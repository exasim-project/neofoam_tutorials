# windAroundBuildings

Atmospheric wind around a block of buildings, OpenFOAM's `simpleFoam` tutorial
(`incompressible/simpleFoam/windAroundBuildings`) run with NeoFOAM's
`incompressibleFluidNeoN`: a turbulent, three-dimensional flow on a snappyHexMesh mesh
(hanging-node refinement, snapped polyhedra, a few highly skewed faces at the building
edges) with NeoN's k-ε closure.

| Setting | Value |
|---|---|
| Geometry | `constant/triSurface/buildings.obj.gz` (OpenFOAM's `tutorials/resources/geometry`) in a 350 × 280 × 140 m box |
| Mesh | blockMesh background (25 20 10), snappyHexMesh around the buildings (surface level 3, refinement box level 2), implicit feature snapping: 185k cells |
| Flow | uniform U = 10 m/s along x, ν = 1.5e-5 m²/s, k-ε with wall functions |
| Solution | SIMPLE (p 0.3, U/k/ε 0.7), p with PCG/diagonal, 400 iterations (NeoN has no `residualControl`) |
| Executor | Serial (`executor` in `system/controlDict`) |
| Cost | ~190 s Serial |

Differences to OpenFOAM's tutorial: p is solved with PCG/diagonal instead of GAMG, the
relaxation is plain SIMPLE, the run stops after 400 iterations, and there is no
surfaceFeatureExtract step.

```bash
cp -r examples/windAroundBuildings/case /tmp/windAroundBuildings
/tmp/windAroundBuildings/Allrun    # OpenFOAM v2406 sourced, NeoFOAM installed
```
