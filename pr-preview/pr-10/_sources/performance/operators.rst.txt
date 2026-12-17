Operators
=========

Why and what is tested
----------------------

The single terms of a transport equation: div, laplacian, grad and ddt, alone and combined,
with the schemes a user would choose. A slow scheme shows up here before it is hidden in an
equation.

Case
----

A field with a known derivative on the unit box with 16³, 32³ and 64³ cells. The charts show the
assembly of the matrix, for grad the evaluation. *Fused* means that NeoN assembles div and
laplacian in one loop. All backends have the same error against the analytical solution.

Speed
-----

Million cells per second, longer is better, on a logarithmic axis. The line through a bar is the
range over all meshes; if it goes beyond the filled dot, a mesh in between was the fastest.

.. raw:: html
   :file: ../_generated/performance/operators.html

All measured times are in ``doc/_generated/performance/operators.csv``,
also those for a vector field.
