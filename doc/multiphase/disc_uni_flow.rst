advection/discUniFlow
=====================

Why and what is tested
----------------------

Advection must move a sharp interface without smearing it, losing mass or leaving
[0, 1]. Here a disc is translated by a uniform velocity, so the exact solution is the
same disc moved by U t, and the shape error over resolution and Courant number measures
NeoN's MULES. This is the paper's advection test (Scheufler & Roenby, arXiv 1801.05382,
sec. 4.2.1); numufoam's stored MULES errors are the reference.

Case
----

.. figure:: /_static/setup/discUniFlow.png
   :alt: Sketch: a disc of radius 0.2 moving from (0.25, 0.25) to (0.75, 0.75) in the unit square

   The unit square (x-z, one cell in y) with its coarsest grid (n = 10). The disc moves
   from (0.25, 0.25) to (0.75, 0.75).

A disc of radius 0.2 starts at (0.25, 0.25) in the unit square (x-z, one cell in y)
and moves with the fixed velocity U = (1, 1) to (0.75, 0.75) at t = 0.5; only alpha is
transported, with a fixed time step set by ``maxAlphaCo``. E1 is
``Σ V |alpha − alpha_exact|`` at t = 0.5.

Parameter changes
-----------------

.. include:: /_generated/advection/discUniFlow/params.rst

Results
-------

.. include:: /_generated/advection/discUniFlow/plots.rst

.. include:: /_generated/advection/discUniFlow/key_results.rst

- ``E1_vs_n``: NeoN's MULES at CFL 0.1 is 0.84 and 0.92 × numufoam's MULES (dashed) on
  n10 and n20 and 1.67 × on n40; the two differ in the interface normal's gradient
  (NeoN: Gauss linear, numufoam: ``pointCellsLeastSquares``).
- ``E1_vs_CFL``: MULES's E1 grows with the Courant number, as numufoam's does.
- Mass is conserved to round-off (mass error ≤ 8.3e-17). alpha stays in [0, 1] at
  CFL 0.1 and leaves it by up to 1.5e-2 at CFL 0.5.
- ``time_per_step``: the advection and the solver wall time per step.

.. include:: /_generated/advection/discUniFlow/changes.rst
