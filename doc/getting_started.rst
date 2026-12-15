Getting started
===============

Prerequisites
-------------

- `pixi <https://pixi.sh>`_.
- OpenFOAM-v2406, which NeoFOAM's ``pybFoam`` is built against. The environment
  sources it from ``$NEOFOAM_BASHRC`` (default
  ``~/OpenFOAM/OpenFOAM-v2406/etc/bashrc``).
- A NeoFOAM checkout (``$NEOFOAM_SRC``), plus the system compilers OpenFOAM was built
  with. For the ``GPU`` executor, CUDA must be under ``/usr/local/cuda``.

The variables are set in ``pixi.toml`` (``[activation.env]``).

Install
-------

.. code-block:: bash

   pixi install                  # the Python environment (Snakemake, pandas, Sphinx, ...)
   pixi run install-neofoam      # build NeoFOAM from $NEOFOAM_SRC into it
   pixi run install              # register the benchmark solvers (pip install -e .)

``install-neofoam`` builds the C++ core (Kokkos with OpenMP, and CUDA when ``nvcc`` is
found), Ginkgo and ``pybFoam`` into the environment. It takes another checkout as an
argument: ``pixi run install-neofoam ~/src/NeoFOAM``. A first build takes about
40 minutes with 4 jobs and needs about 1.6 GB in ``.pixi/build/neofoam``.

Run benchmarks
--------------

.. code-block:: bash

   pixi run benchmark benchmarks/acceleration/tiltedBox --smoke   # one benchmark, smoke rows
   pixi run benchmark benchmarks/acceleration/tiltedBox           # all its rows
   pixi run benchmark benchmarks --smoke                          # every benchmark

``FOLDER`` may hold several benchmarks; each ``study.py`` below it runs, which is the same as
``python study.py [OPTIONS]`` in the benchmark's folder (with OpenFOAM-v2406 sourced).
Options:

``--smoke``
   Run the rows of ``smoke.csv`` instead of ``runs.csv``; they finish in seconds.
``--where COLUMN=VALUE``
   Keep the rows whose ``COLUMN`` is ``VALUE``; repeatable (``--where method=MULES``).
``-j N``
   The number of Snakemake cores (default 4).

A study is NeoFOAM's ``neofoam.tooling.study``: it writes a ``Snakefile`` into the
benchmark's ``results/work/`` (gitignored) and runs it there, so a rerun only redoes
what changed; it does not track the solver's source code, so after changing a method
remove the runs (``results/work/runs/runs``). The command exits non-zero if a run failed.
The singlePhase benchmarks still run the older ``benchmark.yaml`` sweep
(``python -m neofoam_tutorials.run``, its options ``--smoke``, ``--method NAME``, ``-c N``),
into ``results/<category>/<name>/``.

Outputs
-------

Each benchmark writes to its ``results/work/``:

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - File
     - Content
   * - ``results.csv``
     - one row per run: its ``case`` (the row's id), the columns that name its variant
       (``mesh``, ``executor``, ``method``, ...) and the last row of its tables merged on
       the time (the errors at the end time, maxima over time)
   * - ``histories.csv``
     - every row of every run's tables (the time series the charts draw)
   * - ``runs/mesh/<id>``, ``runs/runs/<id>``
     - the meshed and initialised case per row of ``mesh.csv``, the solved case per row
       of ``runs.csv`` (``log.solver``)
   * - ``Snakefile``, ``study.json``
     - the exported study, kept so the run can be repeated

How a benchmark works
---------------------

A benchmark is a folder ``benchmarks/<category>/<name>/``:

``case/``
   The base case in OpenFOAM format, with ``system/preprocess.yaml`` listing the
   preprocess tools (``blockMesh``, ``setAlphaField``, ...) and
   ``system/postProcess.yaml`` the in-situ tables the solver writes (below).
``mesh.csv``
   One row per mesh: the cells of the ``blockMeshDict`` blocks.
``runs.csv``, ``smoke.csv``
   One row per run: its ``mesh`` (an id of ``mesh.csv``), the ``executor`` and the
   entries the benchmark varies (``maxAlphaCo``, ``method``, ``adjustTimeStep``).
   ``smoke.csv`` holds some of its rows.
``study.py``
   The study: which tables a run writes and what is derived from them (``history``),
   how the runs are gathered (``compare``), and the ``charts`` of the documentation page.
``reference/``
   Stored tables (CSV) of other codes and the literature, drawn by the charts.

The helpers are in ``neofoam_tutorials.study``:

.. mermaid::

   flowchart LR
     M["mesh.csv<br/>case/"] -->|"meshes()"| MESH["neofoam preprocess<br/>per mesh"]
     MESH -->|"take mesh and 0/"| SOLVE["solve()<br/>neofoam solver NAME<br/>per row of runs.csv"]
     SOLVE --> COMPARE["compare<br/>gather(): results.csv,<br/>histories.csv"]
     COMPARE --> REPORT["benchmarks/report.py<br/>charts, changes.json"]

``neofoam preprocess`` meshes the case with the row's cells and runs the case's
preprocess tools: NeoFOAM's ``setFields`` and ``setAlphaField`` (exact ``cutCellIso``
volume fractions of the level set of the case's ``system/setAlphaField.py``) or this
repository's ``setAlphaPlane`` and ``setAlphaSamples``. The solvers are NeoFOAM's
``incompressibleVoFNeoN`` and this repository's, registered through the
``neofoam.solvers`` and ``neofoam.region_solvers`` entry points in ``pyproject.toml``:

- ``reconstructInterface``: TwoPhaseFlow's ``reconstructInterface``.
- ``advectorVoF``: TwoPhaseFlow's ``advectorVoF``, with NeoN isoAdvector or MULES.
- ``incompressibleFluidNeoNSweep``: NeoFOAM's ``incompressibleFluidNeoN`` in the
  singlePhase sweep.

They are built from NeoFOAM's models only, and write tables with the same columns as
the reference applications.

In-situ tables
~~~~~~~~~~~~~~

The solvers run NeoFOAM's ``postProcess`` model: ``case/system/postProcess.yaml``
declares tables, each a source, a pipeline of nodes and a write control, and the solver
appends a row per evaluation to ``postProcessing/<name>.csv`` (NeoFOAM's
``doc/reference/postprocessing.rst``). For example the static drop's spurious current
and the pressure inside the drop, at the field write times:

.. code-block:: yaml

   tables:
     - name: maxU
       source: {type: internal, field: U}
       pipeline: [{type: mag}, {type: max, name: maxU}]
       write_control: {write_control_type: stepper}
     - name: p_inside
       source: {type: internal, field: p_rgh}
       pipeline:
         - {type: sphere, center: [0.004, 0.004, 0.0001], radius: 0.001}
         - {type: mean, name: p_inside}
       write_control: {write_control_type: stepper}

On the NeoN solvers only the ``internal`` source works, on the registry fields
(``alpha1``, ``U``, ``p_rgh``, ``p``, ``rho``). This repository adds the sources
``shapeError`` (TwoPhaseFlow's Eshape integrand) and ``startField`` (a field at the start
time) and the nodes ``phaseExtent`` (how far a phase reaches along a direction),
``hydrostaticError`` and ``change``, registered through the
``neofoam.plugins`` entry point ``neofoam_tutorials.postprocess``.

Changes against the snapshot
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The benchmarks show NeoFOAM's results; they do not hold them to a tolerance.
``benchmarks/report.py`` (``neofoam_tutorials.suite.changes``) only flags what moved a lot since the snapshot in
``doc/_generated/<category>/<name>/results.csv``, its rows matched to the run's by the
dimension columns (``mesh``, ``executor``, ``method``, ...):

- **ratio**: a numeric column whose run value is more than 2× or less than 0.5× the
  snapshot's (a sign change too);
- **nan**: a column that has a value in the snapshot and is NaN (or absent) in the run;
- **missing**: a case of the snapshot that the run does not have.

A case only in the run (a new row of ``runs.csv``) is listed as **new**, not flagged.
Every numeric column is compared but the timings (TwoPhaseFlow's ``tRec``, ``Tadv``,
``k1``, ``k2`` and any column ending in ``_s``, e.g. ``wall_s``), and a pair of values
both below 1e-10 in magnitude (round-off) is not compared; there is no per-column
setting.

Add a benchmark
---------------

1. Create ``benchmarks/<category>/<name>/`` with ``case/`` (including
   ``system/preprocess.yaml``), ``mesh.csv``, ``runs.csv``, ``smoke.csv``, ``study.py``
   and the stored tables in ``reference/``. Copying the closest existing benchmark is the
   quickest start.
2. Give the case literal values; a row of the tables overrides them per run.
3. Declare the metrics as in-situ tables in ``case/system/postProcess.yaml`` and list
   their CSVs in ``study.py``; derive what a table cannot hold (a maximum over time, a
   ratio of two tables) in its ``history``. The charts read ``results.csv`` and
   ``histories.csv``, never the cases.
4. Add the columns of its key results to ``KEY`` in ``neofoam_tutorials.report``.
5. Run ``python study.py --smoke``, then ``python ../../report.py <category>/<name>``.

A new solver is a module that exports the solver spec and ``run(argv)``, registered
under ``[project.entry-points."neofoam.solvers"]`` (``module:run``) and
``[project.entry-points."neofoam.region_solvers"]`` (``module:spec``) in
``pyproject.toml`` (then ``pixi run install``). A new preprocess tool is registered under
``neofoam.plugins``, like ``setAlphaPlane``.

Test a new method
-----------------

A reconstruction or advection scheme registered with NeoFOAM (for example through a
``neofoam.plugins`` entry point) needs no change to the benchmark's code: add rows with
it to ``runs.csv`` (and ``smoke.csv``), for example
``n8_Serial_myScheme,n8,myScheme,Serial`` in ``reconstruction/circle``, and run them
alone with ``--where method=myScheme``. Against the snapshot they are new cases, listed
but not flagged.

Change sweeps
-------------

Edit ``mesh.csv`` and ``runs.csv``: a resolution is a row of ``mesh.csv`` (some hold
their larger meshes already) and the runs on it are rows of ``runs.csv``. Rerun the
study: only the new rows run.

.. _refresh-the-results:

Refresh the results in this documentation
-----------------------------------------

The pages show a committed snapshot in ``doc/_generated/``, so the documentation builds
without rerunning benchmarks. To update it, run the benchmarks and then build:

.. code-block:: bash

   pixi run benchmark benchmarks          # or a single benchmark
   pixi run docs                          # the runs into doc/_generated/, then build

``pixi run docs`` runs ``benchmarks/report.py``: for every benchmark with a run in its
``results/work`` it writes ``results.csv``, ``changes.json`` and the shrunk charts of its
``study.py`` into ``doc/_generated/<category>/<name>/`` (``doc/_scripts/sync_results.py``
does the same for the singlePhase runs in ``results/``), renders the tables, and builds
the HTML with ``sphinx-build -W`` into ``doc/_build/html``. Commit ``doc/_generated/`` to
keep the new snapshot.

The readable tables of each page (changed parameters, key results, changes since the
previous snapshot) are rendered from ``runs.csv``, ``smoke.csv``, ``results.csv`` and
``changes.json`` at build time by ``neofoam_tutorials.report`` (singlePhase:
``doc/_scripts/page_tables.py`` and ``doc/_scripts/sync_results.py``). The setup sketches in ``doc/_static/setup/`` are drawn
from the case files; after changing a case, redraw and commit them:

.. code-block:: bash

   pixi run python doc/_scripts/setup_sketches.py                  # all
   pixi run python doc/_scripts/setup_sketches.py reconstruction/circle
