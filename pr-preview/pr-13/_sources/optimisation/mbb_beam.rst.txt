MBB beam topology optimization
==============================

Why and what is shown
---------------------

Topology optimisation finds where a part needs material at all. This tutorial lets GEMSEO design
the stiffest beam that fills half of its space. Every cell of the mesh has a density, so there are
7500 variables, and one solve gives the derivatives by all of them. The MBB beam is the usual test
case of the field.

Case
----

The beam is 6 m long and 1 m high, rests on both ends and is pushed down in the middle. By symmetry
a half of 3 m is enough, with 150 x 50 square cells. The settings are those of Andreassen et al.,
*Efficient topology optimization in MATLAB using 88 lines of code* (2011): half the volume, a
penalty power of 3 and a filter radius of 0.04 times the length. Only the load and the roller
differ: they act on the edge of one cell instead of a single point.

How it works
------------

Use NeoFOAM FEM's ``feat/fem-case-config`` branch. The case separates mesh and
physics in ``constant/solid.yaml``, boundary-condition types in ``0/D.yaml``,
and solver choices in ``system/numerics.yaml``. The tutorial generates the
uniform displacement and load data in ``0/fieldData.vtkhdf``; the reader and
result writer are selected in ``system/controlDict.yaml``.

.. code-block:: bash

   pixi run tutorial tutorials/mbbBeam [--smoke]

It needs neofoam_fem with a density per cell (branch ``feat/fem-case-config``), gemseo-neofoam with inputs
of many values (branch ``feat/array-variables``) and the package ``gemseo-mma``.

``solid.yaml`` gives every cell its density, and ``adjoint.yaml`` names the two results GEMSEO needs:

.. literalinclude:: ../../tutorials/mbbBeam/case/constant/solid.yaml
   :language: yaml

.. literalinclude:: ../../tutorials/mbbBeam/case/system/adjoint.yaml
   :language: yaml

- **Penalty:** a cell of density 0.5 has only an eighth of the stiffness, so half-filled cells do
  not pay and the optimiser decides for filled or empty.
- **Filter:** the stiffness uses the average over a small circle. Without it the result would be a
  checkerboard that changes with every mesh.

``run.py`` sets up the optimisation: lower the compliance, which is how far the load moves, and fill
no more than half.

.. literalinclude:: ../../tutorials/mbbBeam/run.py
   :pyobject: optimise

Results
-------

.. figure:: /_static/mbbBeam/layout.png
   :alt: A truss: a thick top and bottom bar joined by slanted bars, with five open triangles

   ``layout``: the best beam, both halves. Black is filled.

.. figure:: /_static/mbbBeam/history.png
   :alt: The compliance falls from 973 to 225 and meets the reference; the filled share settles at 50 %

   ``history``: every solve. The first steps use too much material and then give it back.

.. list-table::
   :header-rows: 1

   * -
     - Compliance [-]
     - Filled share [%]
   * - Start, evenly half dense
     - 972.5
     - 50.0
   * - Optimum
     - 225.1
     - 50.0
   * - Reference program
     - 225.8
     - 50.0

The compliance is made dimensionless with the load and Young's modulus, as in the paper.

- **GEMSEO finds the known shape,** the truss shown in the paper, 4.3 times as stiff as the even
  beam of the same weight.
- **It agrees with an independent program:** ``reference.py`` solves the same problem with NumPy
  alone and the paper's own optimiser. GEMSEO's result is 0.3 % stiffer.
- **It takes 100 solves, about six minutes,** most of it for starting the solver. After 60 solves
  the compliance changes by less than 0.5 %.

Every solve: :download:`history.csv </_static/mbbBeam/history.csv>`.
