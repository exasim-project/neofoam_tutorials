plateHole
=========

Why and what is shown
---------------------

A hole in a pulled plate raises the stress next to it, where cracks start. This tutorial lets
GEMSEO find the elliptical hole with the lowest peak stress. It shows how to make a solid case a
GEMSEO discipline and how to give GEMSEO exact gradients. The best hole in a very large plate is
known, so the result can be checked.

Case
----

A thin steel plate, 400 mm x 400 mm, is pulled with 100 MPa along x and 50 MPa along y.
By symmetry a quarter is enough. The two half axes of the hole are free between 6 mm and 20 mm,
its area must be at least that of the starting circle with a radius of 10 mm.

For an infinite plate (Inglis) the best ratio of the half axes is that of the pulls, 2 : 1. The
stress is then the same all along the hole: 100 + 50 = 150 MPa, instead of 250 MPa for the circle.

How it works
------------

Use NeoFOAM FEM's ``feat/fem-case-config`` branch. The case separates mesh and
physics in ``constant/solid.yaml``, boundary-condition types in ``0/D.yaml``,
and solver choices in ``system/numerics.yaml``. The tutorial generates the
uniform displacement and load data in ``0/fieldData.vtkhdf``; the reader and
result writer are selected in ``system/controlDict.yaml``.

.. code-block:: bash

   pixi run tutorial tutorials/plateHole [--smoke]

It needs neofoam_fem with the ``adjoint`` model (branch ``feat/shape-gradients``) and gemseo-neofoam
(``main``); ``NEOFOAM_FEM_SRC`` and ``GEMSEO_NEOFOAM_SRC``
select the checkouts.

``plate.py`` describes the case to GEMSEO: the inputs (half axes), how to build the case and how
to read the stress and its gradient.

.. literalinclude:: ../../tutorials/plateHole/plate.py
   :pyobject: discipline

``run.py`` sets up the optimisation: lower the stress, keep the area.

.. literalinclude:: ../../tutorials/plateHole/run.py
   :pyobject: optimise

**The gradient** takes three steps, and one solve gives it for any number of shape variables:

1. The highest stress jumps from place to place, so it has no gradient. ``system/adjoint.yaml``
   asks for a smooth stand-in, the mean of power 100 over the hole. It is slightly below
   the highest stress: 244 MPa instead of 250 MPa for the circle.
2. neofoam_fem computes how this stress changes when any mesh node moves. FEniCS differentiates
   the equations automatically, and one more solve with the same matrix (the adjoint) does the rest.
3. ``geometry.py`` says how far each node moves per millimetre of each half axis. The sum over the
   nodes is the gradient GEMSEO needs.

Results
-------

.. figure:: /_static/plateHole/stress.png
   :alt: Von Mises stress around the circle, 244 MPa above it, and around the best ellipse, 150 MPa

   ``stress``: the first and the best hole, a quarter of each.

.. figure:: /_static/plateHole/history.png
   :alt: Peak stress and half axes over 15 solves, settling on the exact optimum

   ``history``: every solve; dashed lines are the exact optimum of an infinite plate.

.. list-table::
   :header-rows: 1

   * -
     - Half width [mm]
     - Half height [mm]
     - Peak stress [MPa]
   * - Start
     - 10.00
     - 10.00
     - 244.4
   * - Optimum
     - 14.15
     - 7.06
     - 150.3
   * - Exact, infinite plate
     - 14.14
     - 7.07
     - 150.0

- **GEMSEO finds the known shape:** both half axes are within 0.1 % of the exact ones.
- **The peak stress falls by 39 %** with the same hole area.
- **It takes 15 solves, about a minute.** The first steps overshoot to the bounds; from the 11th
  solve on the shape hardly changes.

Every solve: :download:`history.csv </_static/plateHole/history.csv>`.
