cantilever
==========

Why and what is shown
---------------------

The :doc:`mbb_beam` in 3D: GEMSEO designs the stiffest cantilever from a fifth of the material its
space could hold. In 3D the number of cells grows quickly, so this tutorial also shows what makes a
large case affordable: an iterative solver, and every solve on four MPI processes.

Case
----

The cantilever is 2 m long, 1 m high and 1 m wide. One end is fixed to a wall, and the lower edge of
the other end is pushed down. By symmetry half the width is enough: 64 x 32 x 16 cubes, so 32768
densities. The penalty power is 3 and the filter radius 1.5 cells.

How it works
------------

Use NeoFOAM FEM's ``feat/fem-case-config`` branch. The case separates mesh and
physics in ``constant/solid.yaml``, boundary-condition types in ``0/D.yaml``,
and solver choices in ``system/numerics.yaml``. The tutorial generates the
uniform displacement and load data in ``0/fieldData.vtkhdf``; the reader and
result writer are selected in ``system/controlDict.yaml``.

.. code-block:: bash

   pixi run tutorial tutorials/cantilever [--cells-up 32] [--processes 4] [--smoke]

It needs the same branches of neofoam_fem and gemseo-neofoam as the :doc:`mbb_beam`.

.. literalinclude:: ../../tutorials/cantilever/case/constant/solid.yaml
   :language: yaml

- **Iterative solver:** ``linear_solver: iterative`` in ``system/numerics.yaml``. A direct solver needs far
  more memory in 3D.
- **Four processes:** ``NeoFoamDiscipline(..., processes=4)`` starts each solve with ``mpirun``. The
  optimiser itself stays on one process and does not notice.

.. literalinclude:: ../../tutorials/cantilever/run.py
   :pyobject: optimise

- **Scaled objective:** the optimiser may break a limit at a fixed price, 1000 per unit. An
  unscaled compliance is worth more than that, and the result would be 34 % full instead of 20 %.

Results
-------

.. figure:: /_static/cantilever/layout.png
   :alt: Two arched side walls with openings, joined by cross bars, run from the wall to the loaded edge

   ``layout``: the best cantilever, both halves, where the density is above a half. The load acts on
   the lower edge in front.

.. figure:: /_static/cantilever/history.png
   :alt: The compliance falls from 10627 to 399, most of it in 25 solves; the filled share settles at 20 %

   ``history``: every solve. The filled share never goes above the limit.

.. list-table::
   :header-rows: 1

   * - Compliance [-]
     - 32 cells up
     - 16 cells up
   * - Start, evenly filled to a fifth
     - 10627
     - 10249
   * - Optimum
     - 399.0
     - 501.0
   * - Reference program
     - not run
     - 537.8

- **Same material, 27 times as stiff:** a fifth of the space, arranged well.
- **The solver agrees with an independent program:** ``reference_3d.py`` gives GEMSEO's best coarse
  layout the same compliance, to 11 digits.
- **GEMSEO's design is 7 % stiffer than the reference's own.** The problem has many local optima, and
  the two optimisers end in different ones. Neither is proven to be the best.
- **One or four processes give the same result,** to 13 digits for the compliance. A solve of 32768
  cells takes 5 s instead of 8 s, with the start of the solver.
- **The two meshes are not comparable one to one:** the filter radius is 1.5 cells, so the finer mesh
  allows thinner bars.

It stops after 100 solves, twelve and a half minutes on four processes. The last ten lower the compliance by 0.3 %.

Every solve: :download:`history.csv </_static/cantilever/history.csv>`.
