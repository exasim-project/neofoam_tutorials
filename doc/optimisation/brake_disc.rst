Brake disc optimization
=======================

Problem statement
-----------------

Find the lightest vented cast-iron brake disc for each allowed peak pad-face temperature
over ten repeated stops. Vary the five CAD dimensions shown below. The highest von Mises
stress on the pad faces and hat wall, and the maximum axial bending of the pad face,
must each stay at or below the simulated baseline value. FEM checks the candidates
proposed by GEMSEO. The uncertainty analysis then asks how often the selected lighter
design exceeds the baseline values as inputs vary.

.. figure:: /_static/brakeDisc/design-variables.svg
   :alt: Baseline disc cutaway labeling friction ring thickness, vent gap, vane thickness, hat wall thickness and hat height.

   The five design variables on the baseline FreeCAD geometry. The dimension marks
   indicate direction and location. The values shown are the baseline dimensions.

The ten-stop baseline
---------------------

A quarter of a cast-iron disc, 240 mm across, with 24 straight vanes between two rings and a hat
that is bolted to the wheel. The car weighs 1200 kg and stops ten times from 100 km/h, once a
minute, each stop in 4 s. A third of its energy, 162 kJ per stop, goes into this disc, evenly over
both pad faces, strongest at the start of a stop.

.. list-table::
   :header-rows: 1

   * - Where
     - Heat
     - Movement
   * - Pad faces
     - braking heat, and cooling
     - free
   * - All other surfaces
     - cooling to 20 °C air, 60 W/(m² K)
     - free
   * - Top of the hat
     - no heat passes
     - held along the axle, free to expand
   * - The two cuts of the quarter
     - no heat passes
     - no movement across

- **Material:** grey cast iron, E 110 GPa, ν 0.26, expansion 11·10⁻⁶ per K, conductivity
  50 W/(m K), 7200 kg/m³, 460 J/(kg K). Elastic, and free of stress at 20 °C.
- **Cooling is one estimated value:** for a disc spinning in still air, the correlation
  Nu = 0.4 Re^0.5 (`Zedi 2018 <https://hdl.handle.net/10539/26775>`_, eq. 3) gives about
  25 W/(m² K) at 100 km/h; heat radiation adds about 12 near 230 °C. The rest is an allowance for
  the wind while driving. A wider gap therefore cools better only through its larger surface, not
  through more air: an air flow solved with NeoFOAM would follow in a second tutorial.
- **Mesh:** tetrahedra of 5 mm, smaller in the rounded corners, about 31,000 cells, quadratic
  elements. A solve of the ten stops takes about 2.5 minutes, four side by side.

The dimensions GEMSEO may change, in mm, start values in brackets: ring thickness 5–10 (7), gap
6–14 (10), vane thickness 4–9 (6), hat wall 4–9 (7) and hat height 18–32 (24).

From CAD to the trade-off curve
-------------------------------

GEMSEO varies five dimensions in FreeCAD and runs the same meshing and transient FEM workflow
for each design. Gaussian-process surrogates trained on 60 FEM solves predict the responses.
Another 15 solves check those predictions. GEMSEO searches for low-mass designs at a sequence
of peak-temperature limits, subject to the baseline values for pad stress, hat stress and
bending.

.. literalinclude:: ../../tutorials/brakeDisc/brake.py
   :pyobject: Response

- **The outputs are the worst of the ten stops:** the hottest point and the highest von Mises
  stress on the pad faces and on the hat wall, read on the surface itself, and how far the pad face
  bends along the axle between its inner and outer edge.

.. literalinclude:: ../../tutorials/brakeDisc/study.py
   :pyobject: lightest

- **The fast model finds the disc, the solver checks it:** the best discs are solved and added to
  the training data, three times. The optimiser aims 0.05 % to 3 % below the limits, about how much
  the same disc scatters on another mesh.

Mass versus peak temperature
-----------------------------

.. figure:: /_static/brakeDisc/curve.png
   :alt: FEM-evaluated disc mass falls from 4.68 kg at 321 °C to 3.86 kg at 343 °C.

   Each point is a FEM-evaluated candidate for a different peak pad-temperature limit.
   Near the baseline temperature, the selected candidate saves 0.71 kg (14.6%).

.. admonition:: Verifying the hat stress

   Curvature refinement resolves the inner hat fillet where the surface stress peaks.
   For a mesh-sensitive design, optional adaptive refinement changed the ten-stop peak
   from 167.1 to 167.8 MPa. The initial solve took 160 s and the adaptive run took 371 s
   in total. The design sweep uses fixed curvature refinement, and adaptive remeshing
   can verify individual designs.

What changed in the disc
------------------------

.. figure:: /_static/brakeDisc/cad-sheet.svg
   :alt: A cutaway locates section A–A. The overlaid CAD outlines show the selected disc's wider vent gap, thinner friction rings and thinner hat wall.

   The radial section comes from the two STEP models. Dashed gray marks the baseline
   and solid blue marks the selected design.

.. list-table::
   :header-rows: 1

   * -
     - Start disc
     - Best disc, as hot
   * - Ring, gap, vane, hat wall, hat height [mm]
     - 7, 10, 6, 7, 24
     - 6.0, 14, 4, 4, 25.3
   * - Mass [kg]
     - 4.86
     - 4.15 (−15 %)
   * - Hottest point [°C]
     - 333.3
     - 333.1
   * - Stress on the pad faces [MPa]
     - 93.3
     - 85.6
   * - Stress on the hat wall [MPa]
     - 154.3
     - 149.8
   * - Bending [µm]
     - 95.5
     - 84.6

The selected disc uses thinner rings, vanes and hat walls, and a wider vent gap.
At nominal conditions its peak temperature stays close to the baseline while pad stress,
hat stress and bending all decrease.

.. figure:: /_static/brakeDisc/stops.png
   :alt: Over ten stops the hottest point climbs to about 330 °C for both discs; the best disc bends less

   ``stops``: both discs through the ten stops. The best disc starts warmer, since it holds less
   heat, and cools faster.

.. figure:: /_static/brakeDisc/discs.png
   :alt: Both discs with a quarter open: hot pad faces and rings, a cool hat; the stress is highest where the hat meets the ring

   ``discs``: at the end of the tenth stop. The stress peaks in the rounded corner between hat and
   ring.

.. figure:: /_static/brakeDisc/ranking.png
   :alt: Ring thickness drives mass, temperature, pad stress and bending; hat height drives the hat stress. Cooling and braking heat drive most of the uncertainty

   ``ranking``: left, over all allowed dimensions; right, for the best disc under the uncertain
   conditions.

- **Ring thickness decides almost everything,** except the hat stress, which the hat's height
  decides. Vane thickness and hat wall hardly matter, so the optimiser takes the thinnest.

How much margin remains?
------------------------

The conditions vary, most likely as assumed: cooling ±30 %, braking heat ±15 %, conductivity and
stiffness ±10 %, expansion ±5 %, ring thickness ±0.2 mm, and 0 to 1 mm worn off each pad face.
50 solves train a second fast model, 10 more check it, and it then predicts 10,000 random cases.

.. figure:: /_static/brakeDisc/safety.png
   :alt: Histograms of the four outputs; the hottest point is over its limit in 58 % of the cases

   ``safety``: the best disc in 10,000 cases; red is over the start disc's value.

.. list-table::
   :header-rows: 1

   * -
     - Limit
     - Mean
     - Over the limit
     - 95th percentile above reference
     - Model error
   * - Hottest point [°C]
     - 333
     - 344
     - 59 %
     - 71
     - 0.7 %
   * - Stress on the pad faces [MPa]
     - 93
     - 83
     - 9.5 %
     - 2.7
     - 3.5 %
   * - Stress on the hat wall [MPa]
     - 154
     - 151
     - 40 %
     - 20
     - 4.1 %
   * - Bending [µm]
     - 95
     - 93
     - 39 %
     - 13
     - 0.6 %

Across the 10,000 predictions, **66.6% exceeded at least one baseline reference value**.
Those values come from the simulated baseline. The exceedance rates depend on the assumed
input distributions. Cooling is the largest contributor to temperature variation, heat per
stop has the largest influence on both stress outputs, and heat and wear both drive bending.

Checks
------

.. list-table::
   :header-rows: 1

   * - Check
     - Target
     - Result
   * - Heat of one stop without cooling, stored in the disc
     - 162 kJ
     - within 2 % (``test_brake.py``)
   * - Stress in the pad faces during a stop, by hand: E α ΔT / (1 − ν), ΔT ≈ 30 K
     - same size
     - 1 to 2 times (``test_brake.py``)
   * - Finer mesh, 2.5 mm: hottest point, bending, pad stress
     - 2 %, 2 %, 5 %
     - 0.01 %, 1.4 %, 0.9 %
   * - Finer mesh, 3.5 mm: hat stress
     - 5 %
     - 0.2 %
   * - Fast model on 15 discs it has not seen
     - 5 %, stresses 10 %
     - mass 0.7 %, temperature 0.3 %, pad stress 2.8 %, hat stress 3.2 %, bending 2.5 %
   * - Best disc, solved
     - within all limits
     - yes
   * - Uncertainty model on its 10 check solves
     - 5 %, stresses 10 %
     - see the table above

Test case files
---------------

.. code-block:: text

   tutorials/brakeDisc/
   ├── brake.py                     GEMSEO inputs, case pipeline and responses
   ├── disc.FCStd                   Parametric FreeCAD model
   ├── freecad_part.py              Headless STEP exporter
   ├── geometry.py                  CAD dimensions and Gmsh mesh generation
   ├── case/
   │   ├── 0/
   │   │   ├── D.yaml               Displacement boundary-condition types
   │   │   └── T.yaml               Thermal boundary-condition types and CSV load reference
   │   ├── constant/
   │   │   └── solid.yaml           Material, physics and mesh path
   │   └── system/
   │       ├── controlDict.yaml     Time stepping, reads and writes
   │       ├── numerics.yaml        Element degrees and linear solver settings
   │       └── postProcess.yaml     Temperature, stress and displacement outputs
   ├── study.py                     Sampling, surrogates and sensitivity analysis
   ├── run.py                       Trade-off and uncertainty study
   ├── plots.py                     Plots from the study outputs
   └── test_brake.py                 CAD, thermal and study checks

The case pipeline exports ``constant/disc.step`` and generates ``constant/disc.msh``.
It also writes ``0/fieldData.vtkhdf`` for uniform initial and boundary values and
``constant/loads/pad-flux.csv`` for the repeating braking pulse. The solver reads
the mesh path from ``constant/solid.yaml`` and the field reader and result writer
from ``system/controlDict.yaml``.

Run the tutorial
----------------

Use an environment with NeoFOAM FEM at commit ``83441bf`` and gemseo-neofoam
installed, and set FREECAD_ENV to the FreeCAD environment. For GEMSEO 6.3, the study
uses scikit-learn through 1.7.2 and OpenTURNS 1.20 to 1.25. The brake-disc
reference uses that FEM revision's combined ``fenicsxsolid`` command to preserve
the same-mesh quadratic temperature field in the stress calculation. Install that
revision's solver entry points in the tutorial environment.

From the repository root:

.. code-block:: bash

   python tutorials/brakeDisc/run.py --smoke
   python tutorials/brakeDisc/run.py

The smoke run uses a small sample. The full run keeps completed sample tables and
reuses them on subsequent runs.

Every disc of the curve: :download:`curve.csv </_static/brakeDisc/curve.csv>`, the safety table:
:download:`safety.csv </_static/brakeDisc/safety.csv>`, and all numbers:
:download:`summary.json </_static/brakeDisc/summary.json>`.
