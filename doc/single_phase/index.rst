Single phase
============

These benchmarks verify NeoFOAM's single-phase incompressible solver
``incompressibleFluidNeoN`` on NeoN: a laminar transient case run to the steady state
(PISO) and turbulent steady cases (SIMPLE, k-ε and k-ω SST), two of them on
snappyHexMesh meshes around a geometry. Each page says what is tested and why,
describes the case and the parameter changes, and shows and explains the results.

- :doc:`cavity`: laminar lid-driven cavity at Re = 100, PISO to the steady state.
- :doc:`pitz_daily`: turbulent backward-facing step, k-ε, SIMPLE (OpenFOAM's pitzDaily).
- :doc:`wind_around_buildings`: wind around a block of buildings, k-ε, SIMPLE
  (OpenFOAM's windAroundBuildings).
- :doc:`motor_bike`: drag and lift of a motorbike, k-ω SST, SIMPLEC (OpenFOAM's motorBike).

.. toctree::
   :maxdepth: 1

   cavity
   pitz_daily
   wind_around_buildings
   motor_bike
