singlePhase/motorBike
=====================

Why and what is tested
----------------------

External aerodynamics of a complex geometry: the drag and lift of a motorbike and rider
with k-ω SST and wall functions, the quantities an engineer reads off such a run. It
tests NeoFOAM's ``incompressibleFluidNeoN`` (SIMPLEC) with NeoN's k-ω SST closure and
Ginkgo's multigrid on a snappyHexMesh mesh with a prism layer against OpenFOAM-v2406's
``simpleFoam`` on the same case and meshes.

Case
----

OpenFOAM's ``motorBike`` tutorial: inflow U = 20 m/s along x, ν = 1.5e-5 m²/s, the bike
(``motorBike.obj.gz``) snapped into a 20 × 8 × 8 m box with one prism layer on the bike
and the ground, GAMG for p, SIMPLEC with U relaxed by 0.9, 500 iterations. As the tutorial
but started from the uniform inflow (no ``potentialFoam``) and snapped with implicit
feature snapping (there is no surfaceFeatureExtract tool). Cd and Cl are the forces on
the bike's patches over 0.5 U² A_ref (A_ref = 0.75 m², as the tutorial's
``forceCoeffs``): the pressure on the faces plus the wall shear of the wall function,
which reproduces OpenFOAM's ``forceCoeffs`` to 0.3 % on OpenFOAM's own runs.

Parameter changes
-----------------

.. include:: /_generated/singlePhase/motorBike/params.rst

Results
-------

.. include:: /_generated/singlePhase/motorBike/plots.rst

.. include:: /_generated/singlePhase/motorBike/key_results.rst

- ``coefficients``: Cd = 0.4334 (coarse) and 0.4128 (tutorial) against OpenFOAM's
  0.4342 and 0.4134, within 0.2 % on both meshes; pressure drag is 98 % (coarse) and
  96 % (tutorial) of it in both codes. Cl = 0.0409 (coarse) against 0.0404, but 0.0604 (tutorial) against 0.0701: the
  lift on the tutorial mesh is 14 % lower than OpenFOAM's.
- ``history``: Cd and Cl at the writes. They settle on the coarse mesh; on the tutorial
  mesh Cl stays between 0.060 and 0.063 from iteration 100 on (OpenFOAM's between 0.069
  and 0.070), so the lift difference is not a matter of when the run stops.
- ``residuals``: on the coarse mesh all initial residuals are below 1e-3 after 163
  iterations (OpenFOAM: 148); on the tutorial mesh neither code gets there in 500.
- ``wall_time``: the wall time of the 500 iterations; Serial NeoFOAM takes 1.8 to 1.9
  times as long as serial OpenFOAM on the same machine (120 s and 628 s against 62 s and
  343 s).

.. include:: /_generated/singlePhase/motorBike/changes.rst
