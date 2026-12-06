# Examples

Showcase runs of NeoFOAM, each rendered to a video. Unlike `benchmarks/`, they carry no
reference data: they show what the solver can run, on the GPU, at production size.

| Example | What it shows | Mesh | GPU run |
|---|---|---|---|
| [damBreakWithObstacle](damBreakWithObstacle/) | a water column hits a cube in a closed box (OpenFOAM's interIsoFoam tutorial) | 2.06M cells, 128³ | ~1 h to t = 1 s |
| [tankerBraking](tankerBraking/) | a half-full road tanker brakes at 0.5 g for 2 s, the liquid sloshes on | 368k cells, snappyHexMesh | ~70 min to t = 6 s |

## Run

```bash
pixi run example examples/NAME --smoke            # a few steps on a small mesh, Serial, ~1 min
pixi run example examples/NAME                    # the full run on the GPU
pixi run example examples/NAME --render-only      # render an existing run again
PVBATCH=/path/to/ParaView/bin/pvbatch pixi run example examples/NAME --render-only --raytrace
```

`--executor Serial|CPU|GPU` overrides the case's executor. Everything lands in
`results/examples/NAME/`: the run (`case/`), a png per write time (`frames/`),
`NAME.mp4`, `NAME.gif` and `NAME.pvsm` (File → Load State in ParaView opens the same
scene).

Rendering uses the `render` pixi environment (conda-forge ParaView 6.2, raster). The
OSPRay path tracer (`--raytrace`) needs a ParaView with OSPRay, e.g. Kitware's binary,
selected with `PVBATCH`.

## Layout

```
examples/NAME/case/       the OpenFOAM case at production settings; Allrun meshes and runs it
examples/NAME/smoke       foamDictionary edits for --smoke (file, entry, value)
examples/NAME/render.py   the pvbatch scene (_render.py: views, labels, frame loop)
```

Both examples need NeoFOAM with closed domains (pressure reference), the frame
acceleration (`constant/frameAcceleration`) and the non-orthogonal flux correction of
`incompressibleVoFNeoN` (NeoFOAM branch `vofneon/6-closed-tank`, the top of the VoF-on-NeoN
PR stack).
