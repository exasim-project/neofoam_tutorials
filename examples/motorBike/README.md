# motorBike

External aerodynamics of a motorbike and rider, OpenFOAM's `simpleFoam` tutorial
(`incompressible/simpleFoam/motorBike`) run with NeoFOAM's `incompressibleFluidNeoN`:
k-ω SST with wall functions, SIMPLEC and Ginkgo's multigrid on a snappyHexMesh mesh with a
prism layer.

| Setting | Value |
|---|---|
| Geometry | `constant/triSurface/motorBike.obj.gz` (OpenFOAM's `tutorials/resources/geometry`) in a 20 × 8 × 8 m box |
| Mesh | blockMesh background (20 8 8), snappyHexMesh (bike level (5 6), refinement box level 4, one prism layer), implicit feature snapping: 351k cells |
| Flow | inflow U = 20 m/s along x, ν = 1.5e-5 m²/s, k-ω SST with wall functions |
| Solution | SIMPLEC (`consistent yes`, U 0.9), 500 iterations |
| Executor | Serial (`executor` in `system/controlDict`) |
| Cost | ~630 s Serial |

Differences to OpenFOAM's tutorial: the run starts from the uniform inflow (no
`potentialFoam`), the mesh is snapped with implicit feature snapping (no
surfaceFeatureExtract step) and meshed in serial.

```bash
cp -r examples/motorBike/case /tmp/motorBike
/tmp/motorBike/Allrun    # OpenFOAM v2406 sourced, NeoFOAM installed
```
