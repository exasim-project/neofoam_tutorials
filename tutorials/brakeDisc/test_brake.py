"""The brake disc against hand calculations, the study against a formula."""

from __future__ import annotations

import json
import logging
import math
import shutil
from dataclasses import replace
from pathlib import Path

import pandas as pd
import pytest
from brake import (
    DENSITY,
    DIMENSIONS,
    STOP_HEAT,
    TEMPLATE,
    Brake,
    brake_disc,
    disc,
    table,
    write_loads,
)
from geometry import FREECAD_ENV, HAT, INNER, OUTER, Disc, write_step
from neofoam.tooling.casebuild import patch

needs_freecad = pytest.mark.skipif(not FREECAD_ENV.exists(), reason="no FreeCAD: set FREECAD_ENV")


def test_casting_error_and_wear_change_the_part() -> None:
    part = disc(Brake(t_ring=8.0, ring_error=-0.2, wear=0.5))
    assert part == replace(Disc(), t_ring=7.8, wear=0.5)


def test_generated_loads(tmp_path: Path) -> None:
    from neofoam_fem.case_config import load_split_case

    root = tmp_path / "case"
    shutil.copytree(TEMPLATE, root)
    part = disc(Brake())
    write_loads(root, part, heat=1.2, cooling=42.0)
    case = load_split_case(root)
    pads = case.thermal.patches["pads"]
    assert pads.h == 42.0
    assert pads.q * pads.factor.mean(0.0, 60.0) * 60 * part.pad_area == pytest.approx(
        1.2 * STOP_HEAT
    )
    assert case.mechanical.patches["mount"].values == (0.0,)


@needs_freecad
def test_a_thicker_vane_adds_its_volume(tmp_path: Path) -> None:
    # 24 vanes from 62 to 118 mm, six in the quarter; straight, so the change is exact
    thin = write_step(Disc(t_vane=5.0), tmp_path / "thin.step")
    thick = write_step(Disc(t_vane=6.0), tmp_path / "thick.step")
    assert thick - thin == pytest.approx(6 * 1.0 * 10.0 * (118 - 62), rel=0.01)


@needs_freecad
def test_wear_takes_a_layer_off_both_pad_faces(tmp_path: Path) -> None:
    new = write_step(Disc(), tmp_path / "new.step")
    worn = write_step(Disc(wear=1.0), tmp_path / "worn.step")
    faces = math.pi * (2 * OUTER**2 - HAT**2 - INNER**2) / 4
    assert new - worn == pytest.approx(faces, rel=0.03)


@needs_freecad
def test_a_stop_leaves_its_heat_in_the_disc(tmp_path: Path) -> None:
    """Without cooling, the disc holds the heat of the stop, and the hot face is compressed."""
    one_stop = patch("system/controlDict.yaml", {"endTime": 4.0})
    (brake_disc(Brake()) | one_stop | _no_cooling).build_at(tmp_path / "case")
    _solve(tmp_path / "case")
    mass = json.loads((tmp_path / "case/constant/mass.json").read_text())["mass"]
    volume = mass / DENSITY / 4
    mean = table(tmp_path / "case", "heat").iloc[-1] / volume - 293.15
    assert mean * mass * 460.0 == pytest.approx(STOP_HEAT, rel=0.02)
    # E alpha dT / (1 - nu) with the face about 30 K over the ring's mean at the average heat
    hand = 110e9 * 11e-6 * 30 / (1 - 0.26)
    assert hand < table(tmp_path / "case", "pad_stress").max() < 2 * hand


def _no_cooling(case: object) -> None:
    write_loads(case.path, disc(Brake()), 1.0, 0.0)  # type: ignore[attr-defined]


def _solve(case: Path) -> None:
    import subprocess

    with (case / "log").open("w") as log:
        subprocess.run(
            ["neofoam", "solver", "thermoelasticsolid"],
            cwd=case,
            check=True,
            stdout=log,
            stderr=log,
        )


@pytest.fixture
def formula() -> object:
    """60 discs of a formula in place of the solver."""
    pytest.importorskip("sklearn")
    pytest.importorskip("openturns")
    logging.getLogger("gemseo").setLevel(logging.ERROR)
    from study import evenly

    space = evenly(DIMENSIONS)
    points = space.compute_samples(60)
    data = pd.DataFrame(points, columns=list(DIMENSIONS))
    data["mass"] = 1 + 0.5 * data["t_ring"] + 0.03 * data["t_vane"]
    data["temperature"] = 500 - 25 * data["t_ring"]
    data["stress"] = 80 + 20 / data["t_hat"]
    data["hat_stress"] = 100 + data["h_hat"]
    data["tilt"] = 400 / data["h_hat"]
    return data


def test_the_study_finds_the_lightest_disc_of_a_formula(formula: pd.DataFrame) -> None:
    from study import learn, lightest

    model = learn(formula, DIMENSIONS)
    best = lightest(model, DIMENSIONS, {"temperature": 320.0, "stress": 84.0})
    assert best is not None
    assert best["t_ring"] == pytest.approx(7.2, rel=0.01)  # 500 - 25 t = 320
    assert best["t_vane"] == pytest.approx(4.0, rel=0.01)
    assert best["t_hat"] >= 5.0 * 0.99  # 80 + 20 / t <= 84
    assert lightest(model, DIMENSIONS, {"temperature": 200.0}) is None


def test_the_ranking_names_the_input_that_matters(formula: pd.DataFrame) -> None:
    from study import evenly, learn, ranking

    ranks = ranking(learn(formula, DIMENSIONS), evenly(DIMENSIONS))
    assert ranks.loc["t_ring", "temperature"] == pytest.approx(1.0, abs=0.1)
    assert ranks.loc["gap", "temperature"] == pytest.approx(0.0, abs=0.05)
    assert ranks.loc["h_hat", "tilt"] == pytest.approx(1.0, abs=0.1)
