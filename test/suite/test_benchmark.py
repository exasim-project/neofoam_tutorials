"""The swept variants of a smoke and ``--method`` run, and the sweep rules of a benchmark,
on the benchmarks' files."""

from __future__ import annotations

from pathlib import Path

import pytest

from neofoam_tutorials.suite.benchmark import dimensions, load, name, rules

BENCHMARKS = Path(__file__).resolve().parents[2] / "benchmarks"
CIRCLE = BENCHMARKS / "reconstruction" / "circle"
SPEC = load(CIRCLE)


def test_smoke_method_run_sweeps_the_smoke_variants_and_the_method() -> None:
    dims = dimensions(SPEC, smoke=True, methods=["myScheme"])

    assert name(CIRCLE) == "reconstruction/circle"
    assert list(dims["mesh"]) == ["n8", "n16"]
    assert dims["neo_n_control_config"] == {"Serial": {"executor": "Serial"}}
    assert dims["reconstruction_scheme_config"] == {
        "myScheme": {"reconstructionScheme": "myScheme"}
    }


@pytest.mark.parametrize(
    ("benchmark", "expected"),
    [
        ("reconstruction/circle", ["all", "setup_mesh", "blockMesh", "setup", "solve"]),
        (
            "singlePhase/windAroundBuildings",
            ["all", "setup_mesh", "blockMesh", "setup", "solve", "snappyHexMesh", "checkMesh"],
        ),
    ],
)
def test_rules_add_the_mesh_tools_of_the_case_preprocess(
    benchmark: str, expected: list[str]
) -> None:
    assert rules(BENCHMARKS / benchmark) == expected
