Equations
=========

Why and what is tested
----------------------

Assembling the momentum and the pressure equation: building the equation from its terms and
filling the matrix and the right-hand side. The momentum equation includes the gradient of the
velocity and the viscous stress. The solution of the equations is not timed.

Case
----

The unit box with 16³, 64³ and 128³ cells and the solver's schemes. Every equation is assembled
13 times; the time is the median without the first 3 calls, and the median of 3 program
starts. NeoN's matrices agree with OpenFOAM's to a relative difference below 1e-6.

Speed on 128³ cells
-------------------

Million cells per second, longer is better. The axis is logarithmic: every grid line is 10
times as fast as the one before. The most expensive one comes first.

.. raw:: html
   :file: ../_generated/performance/equations.html

All measured times are in ``doc/_generated/performance/equations.csv``.
