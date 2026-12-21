Optimisation
============

Tutorials that let GEMSEO change a NeoFOAM case until it is as good as it gets. They use
gemseo-neofoam, which turns a case into a GEMSEO discipline.

- :doc:`plate_hole`: the shape of a hole with the lowest stress, with exact gradients.
- :doc:`mbb_beam`: where a beam needs material, with a density per cell.
- :doc:`cantilever`: the same in 3D, each solve on four processes.

- :doc:`brake_disc`: a mass–temperature trade-off and uncertainty after ten braking stops.

Run the structural tutorials in an environment that has NeoFOAM FEM's
``main`` branch installed. This registers the ``elasticsolid`` command with
NeoFOAM. The brake-disc tutorial requires a FEM build with the
``thermoelasticsolid`` command. ``NEOFOAM_FEM_ENV``, ``NEOFOAM_FEM_SRC`` and
``GEMSEO_NEOFOAM_SRC`` select the environment and source checkouts.

.. toctree::
   :maxdepth: 1

   plate_hole
   mbb_beam
   cantilever
   brake_disc
