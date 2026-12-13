Performance
===========

How fast are NeoN's operators, compared with OpenFOAM? Each benchmark times one group of the
operators that NeoFOAM's solver ``incompressibleFluidNeoN`` is built from, on NeoN's
``Serial``, ``CPU`` and ``GPU`` executors and in OpenFOAM-v2406 (through ``pybFoam``).

- :doc:`operators`: single terms (div, laplacian, grad, ddt) with different schemes.
- :doc:`equations`: assembly of the momentum, the pressure and the turbulence equations.
- :doc:`field_operations`: the steps between the equations, such as fluxes and the velocity
  update.

The linear solver is not included.

Time of a time step
-------------------

Nanoseconds per cell on 128³ cells, shorter is better. The bars add up the operators of
:doc:`equations` and :doc:`field_operations` and show which of them take the time. A time step
calls the momentum and the turbulence equations once and all other operators twice (one outer
iteration with two pressure correctors).

.. raw:: html
   :file: ../_generated/performance/time_step.html

How it is measured
------------------

No solver runs: the input fields come from a formula. Every operator is called several times;
the pages show the median. OpenFOAM and ``Serial`` use 1 core, ``CPU`` uses all 8 cores.

.. list-table:: The measured versions
   :widths: 20 80

   * - NeoFOAM
     - branch ``feat/casebuild-study`` (``8cd3992``), with three bindings that are not on a
       branch yet: ``copy_from_host``, ``evaluate_explicit`` and ``PDE.residual``
   * - NeoN
     - branch ``develop`` (``0d3cf7b``)
   * - OpenFOAM
     - v2406
   * - Hardware
     - AMD Ryzen 7 7800X3D, NVIDIA GeForce RTX 4070

The numbers are a first snapshot; making the operators faster is future work. To measure again,
see ``benchmarks/performance/README.md``.

.. toctree::
   :maxdepth: 1

   operators
   equations
   field_operations
