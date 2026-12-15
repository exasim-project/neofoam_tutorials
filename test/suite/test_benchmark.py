"""The swept variants of a smoke run, on the cavity benchmark's files."""

from __future__ import annotations

from pathlib import Path

from neofoam_tutorials.suite.benchmark import dimensions, load, name

CAVITY = Path(__file__).resolve().parents[2] / "benchmarks" / "singlePhase" / "cavity"
SPEC = load(CAVITY)


def test_smoke_run_sweeps_the_smoke_variants() -> None:
    dims = dimensions(SPEC, smoke=True)

    assert name(CAVITY) == "singlePhase/cavity"
    assert list(dims["mesh"]) == ["n20"]
    assert dims["neo_n_control_config"] == {"Serial": {"executor": "Serial"}}
