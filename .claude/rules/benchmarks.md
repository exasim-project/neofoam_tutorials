---
paths:
  - "benchmarks/**"
---

# Benchmark rules

A benchmark is a reproducible NeoFOAM run that anyone can repeat from pixi and that
shows the current state of the verification.

## Reproducible from pixi

- `python study.py` (or `pixi run benchmark benchmarks/<category>/<name>`) runs it end to
  end, and `--smoke` runs the rows of `smoke.csv`; no manual steps, no machine-specific
  paths.
- Everything the run needs is in the benchmark folder (`study.py`, `mesh.csv`,
  `runs.csv`, `smoke.csv`, `case/`) or the pixi environment. A run is a row of a table,
  not a config entry: a new mesh, method or executor is a new row.
- Reference data from other codes or papers is committed in `reference/` (CSV) with
  its source noted; it is shown next to the results, not used to pass or fail them.

## Outputs come from the solver

- The solver writes the outputs during the run through NeoFOAM's postprocessing
  (`case/system/postProcess.yaml`).
- When postprocessing cannot compute something yet, prefer adding a reusable member
  (NeoFOAM, or this package's `postprocess/`) over a script for one benchmark.

## Gathering and plots use the standard patterns

- A study's `compare` gathers its runs with `neofoam_tutorials.study.gather`; its
  `charts` use the helpers in `suite/plots.py`, and `benchmarks/report.py` draws them
  into the documentation's snapshot, so benchmarks look and work alike.
- A pattern that more than one benchmark needs belongs in `src/neofoam_tutorials/`, not
  copied between benchmarks.

## study.py

- Start with a short docstring: what is simulated, what the tables sweep, and where any
  reference data comes from.
- The benchmark-specific parts only: the tables it reads, the derived columns
  (`history`), `compare`, `study(table)` and `charts`.

The singlePhase benchmarks still use the older `benchmark.yaml` sweep (`suite/`,
`neofoam_tutorials.run`).
