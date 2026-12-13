Field operations
================

Why and what is tested
----------------------

The steps of the pressure-velocity coupling between the equations: rAU and HbyA from the
momentum matrix, the fluxes, the correction of the velocity and the continuity error.

Case
----

The unit box with 8³ to 128³ cells and the solver's schemes. Every operation is called
13 times; the time is the median without the first 3 calls, and the median of 3 program
starts. NeoN's results agree with OpenFOAM's to a relative difference below 1e-6.

Speed
-----

Million cells per second, longer is better, on a logarithmic axis. The line through a bar is the
range over all meshes; if it goes beyond the filled dot, a mesh in between was the fastest. The most
expensive operation comes first.

.. raw:: html
   :file: ../_generated/performance/fieldOperations.html

``constrain HbyA`` is missing in the chart: it works on the boundary only.

All measured times are in ``doc/_generated/performance/fieldOperations.csv``.
