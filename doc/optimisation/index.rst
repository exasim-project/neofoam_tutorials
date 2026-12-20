Optimisation
============

Tutorials that let GEMSEO change a NeoFOAM case until it is as good as it gets. They use
gemseo-neofoam, which turns a case into a GEMSEO discipline.

- :doc:`plate_hole`: the shape of a hole with the lowest stress, with exact gradients.
- :doc:`mbb_beam`: where a beam needs material, with a density per cell.
- :doc:`cantilever`: the same in 3D, each solve on four processes.
- :doc:`brake_disc`: a lighter brake disc from a CAD model, with a fast model and its uncertainty.

They run in neofoam_fem's pixi environment. ``NEOFOAM_FEM_ENV``, ``NEOFOAM_FEM_SRC`` and
``GEMSEO_NEOFOAM_SRC`` select the environment and the checkouts (defaults in ``pixi.toml``).

.. toctree::
   :maxdepth: 1

   plate_hole
   mbb_beam
   cantilever
   brake_disc
