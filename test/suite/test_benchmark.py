"""The swept variants of a smoke and ``--method`` run, on the circle benchmark's files, and
the sweep rules of a case's ``preprocess.yaml``."""

from __future__ import annotations

from pathlib import Path

import pytest

from neofoam_tutorials.suite.benchmark import dimensions, load, name, rules

CIRCLE = Path(__file__).resolve().parents[2] / "benchmarks" / "reconstruction" / "circle"
SPEC = load(CIRCLE)


def test_smoke_method_run_sweeps_the_smoke_variants_and_the_method() -> None:
    dims = dimensions(SPEC, smoke=True, methods=["myScheme"])

    assert name(CIRCLE) == "reconstruction/circle"
    assert list(dims["mesh"]) == ["n8", "n16"]
    assert dims["neo_n_control_config"] == {"Serial": {"executor": "Serial"}}
    assert dims["reconstruction_scheme_config"] == {
        "myScheme": {"reconstructionScheme": "myScheme"}
    }


def test_rules_without_preprocess_are_the_sweep_rules() -> None:
    assert rules(CIRCLE) == ["all", "setup_mesh", "blockMesh", "setup", "solve"]


@pytest.mark.parametrize(
    ("tools", "expected"),
    [
        (["blockMesh"], []),
        (["blockMesh", "snappyHexMesh", "checkMesh"], ["snappyHexMesh", "checkMesh"]),
    ],
)
def test_rules_add_the_mesh_tools_of_the_case_preprocess(
    tmp_path: Path, tools: list[str], expected: list[str]
) -> None:
    system = tmp_path / "case" / "system"
    system.mkdir(parents=True)
    (system / "preprocess.yaml").write_text(
        "tools:\n" + "".join(f"  - tool: {tool}\n" for tool in tools)
    )
    assert rules(tmp_path) == ["all", "setup_mesh", "blockMesh", "setup", "solve", *expected]
