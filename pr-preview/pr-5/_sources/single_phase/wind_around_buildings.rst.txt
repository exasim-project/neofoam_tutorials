singlePhase/windAroundBuildings
===============================

Why and what is tested
----------------------

A turbulent, three-dimensional flow around a geometry, on a mesh snapped to it: the wind
around a block of buildings with k-ε and wall functions. It tests NeoFOAM's
``incompressibleFluidNeoN`` (SIMPLE) on a snappyHexMesh mesh (hanging-node refinement,
snapped polyhedra, a few highly skewed faces at the building edges) with NeoN's k-ε
closure against OpenFOAM-v2406's ``simpleFoam`` on the same case and meshes.

Case
----

OpenFOAM's ``windAroundBuildings`` tutorial: uniform wind U = 10 m/s along x over the
ground, ν = 1.5e-5 m²/s, the buildings (``buildings.obj.gz``) snapped into a 350 × 280 ×
140 m box. NeoFOAM-cpp's variant of the case: p solved with PCG/diagonal, plain SIMPLE
(p relaxed by 0.3, U, k, ε by 0.7), 400 iterations (NeoN has no ``residualControl``), and
the mesh snapped with implicit feature snapping (there is no surfaceFeatureExtract tool).
The wind is measured as the volume-weighted mean \|U\| / U_inlet below 5 m among the
buildings (``U_ped``, the pedestrian level) and in the wake behind them (``U_wake``), and
as \|U\| profiles over the height at four stations (upstream, two streets, the wake).

Parameter changes
-----------------

.. include:: /_generated/singlePhase/windAroundBuildings/params.rst

Results
-------

.. include:: /_generated/singlePhase/windAroundBuildings/plots.rst

.. include:: /_generated/singlePhase/windAroundBuildings/key_results.rst

- ``wind_speed``: ``U_ped`` = 0.536 (coarse) and 0.496 (tutorial) against OpenFOAM's
  0.532 and 0.494, ``U_wake`` = 0.310 and 0.294 against 0.313 and 0.297: within 1.1 %
  on both meshes.
- ``profiles``: NeoFOAM (solid) on top of OpenFOAM (dashed) upstream and in the streets;
  the largest RMS difference of a profile is 5.4 % of U_inlet (coarse, in the wake, at
  the building height) and 6.4 % (tutorial, in the street at x = 150 m). Heights inside
  a building have no value; the finer mesh resolves a building at x = 90 m below 30 m.
- ``residuals``: neither code meets the tutorial's 1e-4 in 400 iterations. On the coarse
  mesh the Ux residual falls to 3.6e-4 by iteration 220 and then rises again, as
  OpenFOAM's does (3.2e-4 at 137); on the tutorial mesh it still falls at iteration 400
  (3.5e-4, OpenFOAM 6.8e-4).
- ``wall_time``: the wall time of the 400 iterations; Serial NeoFOAM takes as long as
  serial OpenFOAM (34 s and 188 s against 33 s and 185 s on the same machine).

.. include:: /_generated/singlePhase/windAroundBuildings/changes.rst
