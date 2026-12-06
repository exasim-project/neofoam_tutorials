# damBreakWithObstacle

OpenFOAM's `interIsoFoam/damBreakWithObstacle` on NeoFOAM's `incompressibleVoFNeoN`
(MULES): a water column (0.6 × 0.19 × 0.75 m) collapses in a 1 m box and hits a cube
(0.26 m) in the middle. Rendered as a side and a top view of the free surface.

| Setting | Value |
|---|---|
| Mesh | blockMesh 128³ minus the cube (subsetMesh): 2.06M cells |
| Domain | closed: the tutorial's open top is a wall; p levelled to 1 bar at (0.05 0.95 0.95) |
| Time | t = 0–1 s, adaptive Δt (maxCo = maxAlphaCo = 0.75), writes every 0.02 s |
| Pressure | Ginkgo CG with an fp32 AMG preconditioner (`p_rgh.json`) |
| Executor | GPU, Umpire memory pool 6 GB |
| Cost | ~57 min on one GPU, ~5.5 GB GPU memory, 46 MB per write (ascii, gzip) |

Why closed: with the tutorial's open top (`totalPressure` / `pressureInletOutletVelocity`)
the air at the outlet accelerates without bound from t ≈ 0.4 s at 128³ (360 m/s by
t = 0.7 s). NeoN evaluates `totalPressure` as a fixed value at p0 and
`pressureInletOutletVelocity` as zeroGradient, without the inflow-dependent parts. The
closed box stays stable to t = 1 s (air below 18 m/s).

```bash
pixi run example examples/damBreakWithObstacle --smoke
pixi run example examples/damBreakWithObstacle
```
