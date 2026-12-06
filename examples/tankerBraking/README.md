# tankerBraking

A road tanker (horizontal cylinder, D = 2 m, L = 6 m, sealed, half full of water) brakes
at 0.5 g for 2 s and then stands still; the liquid surges forward, fills the front of the
tank and sloshes back. Rendered as the free surface in a glass tank whose wall shows where
the liquid touches it.

| Setting | Value |
|---|---|
| Mesh | snappyHexMesh of a `searchableCylinder` (no STL), 0.05 m background, one level at the wall: 368k cells |
| Braking | `constant/frameAcceleration`: a(t) ramps to −4.905 m/s² in x over 0.2 s, holds to 2 s, ramps to 0 by 2.2 s; the liquid sees g − a(t) |
| Domain | sealed: p levelled to 1 bar at (3 0 0.9) |
| Time | t = 0–6 s, adaptive Δt (maxCo = maxAlphaCo = 0.5), writes every 0.05 s |
| Pressure | Ginkgo CG with an fp32 AMG preconditioner, one non-orthogonal corrector |
| Executor | GPU, Umpire memory pool 3 GB |
| Cost | ~70 min on one GPU |

Known: the water volume varies by up to 0.75 % during braking; the local continuity
error (mean 5e-7 per step) is still well above interFoam's, likely from the loose
`p_rghFinal` criterion (rhs_norm 1e-7).

```bash
pixi run example examples/tankerBraking --smoke
pixi run example examples/tankerBraking
```
