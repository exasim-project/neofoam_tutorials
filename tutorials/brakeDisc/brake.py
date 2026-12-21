"""The brake disc as a GEMSEO discipline: dimensions and conditions in, heat and stress out."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from gemseo_neofoam import NeoFoamDiscipline, Variables
from geometry import Disc, write_mesh, write_step
from neofoam.tooling.casebuild import CaseDir, Pipeline, from_template, patch
from neofoam_fem.field_io import write_uniform
from pydantic import Field

TEMPLATE = Path(__file__).parent / "case"
DENSITY = 7200.0  # [kg/m3]
#: the heat of one stop in one front disc: 35 % of a 1200 kg car's energy at 100 km/h [J]
STOP_HEAT = 0.35 * 0.5 * 1200.0 * (100 / 3.6) ** 2
STOP_TIME = 4.0  # [s]
MESH_SIZE = 5.0  # [mm]
#: the inputs a designer chooses; the others are the conditions, known only roughly
DIMENSIONS = ("t_ring", "gap", "t_vane", "t_hat", "h_hat")


class Brake(Variables):
    t_ring: float = Field(7.0, ge=5.0, le=10.0, description="thickness of a ring [mm]")
    gap: float = Field(10.0, ge=6.0, le=14.0, description="air gap between the rings [mm]")
    t_vane: float = Field(6.0, ge=4.0, le=9.0, description="thickness of a vane [mm]")
    t_hat: float = Field(7.0, ge=4.0, le=9.0, description="wall thickness of the hat [mm]")
    h_hat: float = Field(24.0, ge=18.0, le=32.0, description="height of the hat [mm]")
    cooling: float = Field(60.0, ge=30.0, le=90.0, description="cooling by the air [W/m2/K]")
    heat: float = Field(1.0, ge=0.7, le=1.3, description="heat of a stop, over the nominal [-]")
    conductivity: float = Field(50.0, ge=35.0, le=65.0, description="[W/m/K]")
    stiffness: float = Field(110.0, ge=77.0, le=143.0, description="Young's modulus [GPa]")
    expansion: float = Field(11.0, ge=9.0, le=13.0, description="thermal expansion [1e-6/K]")
    ring_error: float = Field(0.0, ge=-0.4, le=0.4, description="casting error of a ring [mm]")
    wear: float = Field(0.0, ge=0.0, le=1.0, description="worn off each pad face [mm]")


class Response(Variables):
    mass: float = Field(description="mass of the whole disc [kg]")
    temperature: float = Field(description="hottest point of the pad faces, ten stops [degC]")
    stress: float = Field(description="highest von Mises stress on the pad faces [MPa]")
    hat_stress: float = Field(description="highest von Mises stress on the wall of the hat [MPa]")
    tilt: float = Field(description="most the pad face bends along the axle, ten stops [um]")


def disc(brake: Brake) -> Disc:
    """The dimensions as cast and worn."""
    sizes = {name: getattr(brake, name) for name in DIMENSIONS}
    sizes["t_ring"] += brake.ring_error
    return Disc(**sizes, wear=brake.wear)


def brake_disc(brake: Brake) -> Pipeline:
    """The case for *brake*: the template with its mesh, material, heat and cooling."""
    part = disc(brake)

    def mesh(case: CaseDir) -> None:
        constant = case.path / "constant"
        quarter = write_step(part, constant / "disc.step")
        write_mesh(part, constant / "disc.step", constant / "disc.msh", MESH_SIZE)
        mass = 4 * quarter * 1e-9 * DENSITY
        (constant / "mass.json").write_text(json.dumps({"mass": mass}) + "\n")

    settings = {
        "material.E": brake.stiffness * 1e9,
        "material.alpha": brake.expansion * 1e-6,
        "material.k": brake.conductivity,
        "material.rho": DENSITY,
    }

    def loads(case: CaseDir) -> None:
        write_loads(case.path, part, brake.heat, brake.cooling)

    return from_template(TEMPLATE) | patch("constant/solid.yaml", settings) | loads | mesh


def write_loads(root: Path, part: Disc, heat: float, cooling: float) -> None:
    values = {
        "T/internalField": 293.15,
        "D/internalField": [0.0, 0.0, 0.0],
        "D/mount/value": 0.0,
        "D/cut_x/value": 0.0,
        "D/cut_y/value": 0.0,
    }
    for patch_name in ("pads", "hat", "wall"):
        values[f"T/{patch_name}/h"] = cooling
        values[f"T/{patch_name}/T_inf"] = 293.15
    write_uniform(root / "0/fieldData.vtkhdf", values)
    # A triangular pulse deposits the specified energy over one stop.
    peak = 2 * heat * STOP_HEAT / STOP_TIME / part.pad_area
    loads = root / "constant/loads"
    loads.mkdir(exist_ok=True)
    (loads / "pad-flux.csv").write_text(f"time_s,flux_W_m2\n0,{peak}\n{STOP_TIME},0\n")


def table(case: Path, name: str) -> pd.Series:
    """A table of the solve: its value at every time [s]."""
    return pd.read_csv(case / f"postProcessing/{name}.csv", index_col="time").iloc[:, -1]


def response(case: Path) -> Response:
    tilt = table(case, "pad_outer") - table(case, "pad_inner")
    return Response(
        mass=json.loads((case / "constant/mass.json").read_text())["mass"],
        temperature=table(case, "pad_temperature").max() - 273.15,
        stress=table(case, "pad_stress").max() / 1e6,
        hat_stress=table(case, "hat_stress").max() / 1e6,
        tilt=tilt.abs().max() * 1e6,
    )


def discipline(run_root: Path, processes: int = 1) -> NeoFoamDiscipline:
    return NeoFoamDiscipline(
        brake_disc, "thermoelasticsolid", response, run_root, processes=processes
    )
