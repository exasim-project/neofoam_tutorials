Performance
===========

Why and what is tested
----------------------

How fast are the operators that NeoFOAM's solver ``incompressibleFluidNeoN`` calls in a time
step, and which of them take the time? Every operator is timed on its own, on NeoN's
``Serial``, ``CPU`` and ``GPU`` executors and in OpenFOAM-v2406 (through ``pybFoam``). The
linear solver is not included.

Case
----

The unit box with 128³ cells. No solver runs: the input fields come from a formula, and the
schemes are the solver's. Every operator is called 13 times; its time is the median without
the first 3 calls, and the median of 3 program starts. NeoN's results agree with OpenFOAM's
to a relative difference below 1e-6.

A time step calls the momentum assembly once and all other operators twice (one outer
iteration with two pressure correctors). OpenFOAM and ``Serial`` use 1 core, ``CPU`` uses all
8 cores.

Time of a time step
-------------------

Nanoseconds per cell, shorter is better. The bars show which operators take the time.

.. raw:: html
   :file: _generated/performance/time.html

Speed of each operator
----------------------

Million cells per second, longer is better. The axis is logarithmic: every grid line is 10
times as fast as the one before. The most expensive operators come first.

.. raw:: html
   :file: _generated/performance/speed.html

- Assembling the momentum equation is the most expensive operator on every backend.
- An operator with a short bar costs the most time per call.
- ``constrain HbyA`` is missing in this chart: it works on the boundary only.

These numbers are a first snapshot of NeoN's ``develop`` branch, on an AMD Ryzen 7 7800X3D and
an NVIDIA GeForce RTX 4070. They show where the time goes; making the operators faster is
future work.

All measured times, also on the smaller meshes, are in
``doc/_generated/performance/results.csv``; ``benchmarks/performance/README.md`` says how to
measure them again.
