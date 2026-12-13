Equations
=========

Why and what is tested
----------------------

Assembling the equations of the solver: building each equation from its terms and filling the
matrix and the right-hand side. The solution of the equations is not timed. For turbulence, the
two equations of the k-ω SST model are assembled.

Case
----

The unit box with 8³ to 128³ cells. Every equation is assembled 13 times; the time is the median
without the first 3 calls, and the median of 3 program starts. NeoN's matrices agree with
OpenFOAM's to a relative difference below 1e-6. The blending functions and production terms of
the turbulence model are computed beforehand and not timed.

The charts show million cells per second, higher is better, on a logarithmic axis.

Momentum
--------

.. math::

   \frac{\partial \mathbf{U}}{\partial t} + \nabla\cdot(\phi\,\mathbf{U})
   - \nabla\cdot(\nu_\text{eff}\,\nabla\mathbf{U})
   - \nabla\cdot\left(\nu_\text{eff}\,\text{dev2}\left((\nabla\mathbf{U})^T\right)\right) = 0

.. raw:: html
   :file: ../_generated/performance/momentum.html

Pressure
--------

.. math::

   \nabla\cdot\left(\frac{1}{A}\,\nabla p\right) = \nabla\cdot\phi_{HbyA}

.. raw:: html
   :file: ../_generated/performance/pressure.html

Turbulence: k
-------------

.. math::

   \frac{\partial k}{\partial t} + \nabla\cdot(\phi\,k) - \nabla\cdot(D_k\,\nabla k)
   = P_k - \frac{2}{3}(\nabla\cdot\mathbf{U})\,k - \beta^*\omega\,k

.. raw:: html
   :file: ../_generated/performance/k.html

Turbulence: ω
-------------

.. math::

   \frac{\partial \omega}{\partial t} + \nabla\cdot(\phi\,\omega) - \nabla\cdot(D_\omega\,\nabla\omega)
   = P_\omega - \frac{2}{3}\gamma\,(\nabla\cdot\mathbf{U})\,\omega - \beta\,\omega^2
   - (F_1 - 1)\,\frac{CD_{k\omega}}{\omega}\,\omega

.. raw:: html
   :file: ../_generated/performance/omega.html

All measured times are in ``doc/_generated/performance/equations.csv``.
