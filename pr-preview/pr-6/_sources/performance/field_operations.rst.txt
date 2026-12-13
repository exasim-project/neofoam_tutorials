Field operations
================

Why and what is tested
----------------------

The steps of the pressure-velocity coupling between the equations: rAU and HbyA from the
momentum matrix, the fluxes, the correction of the velocity and the continuity error.

Case
----

The unit box with 16³, 64³ and 128³ cells and the solver's schemes. Every operation is called
13 times; the time is the median without the first 3 calls, and the median of 3 program
starts. NeoN's results agree with OpenFOAM's to a relative difference below 1e-6.

Speed on 128³ cells
-------------------

Million cells per second, longer is better. The axis is logarithmic: every grid line is 10
times as fast as the one before. The most expensive one comes first.

.. raw:: html
   :file: ../_generated/performance/fieldOperations.html

``constrain HbyA`` is missing in the chart: it works on the boundary only.

All measured times are in ``doc/_generated/performance/fieldOperations.csv``.
