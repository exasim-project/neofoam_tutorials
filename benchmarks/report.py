"""The charts and tables of the documentation's benchmark pages: ``python report.py [NAME ...]``.

For every benchmark (``<category>/<name>``; default: each with a run in its
``results/work``) the run replaces the snapshot ``doc/_generated/<category>/<name>/``:
``results.csv``, ``changes.json`` (the drastic changes against the replaced snapshot) and
the charts of its ``study.py``. Then the include files of every page are rendered
(:mod:`neofoam_tutorials.report`).
"""

import importlib.util
import sys
from types import ModuleType

from neofoam_tutorials.report import BENCHMARKS, names, render_all, write_snapshot


def study(name: str) -> ModuleType:
    """The benchmark's ``study.py``."""
    path = BENCHMARKS / name / "study.py"
    spec = importlib.util.spec_from_file_location(name.replace("/", "_"), path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot import {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(argv: list[str]) -> None:
    run = [n for n in names() if (BENCHMARKS / n / "results" / "work" / "results.csv").exists()]
    for name in argv or run:
        write_snapshot(name, study(name).charts)
        print(f"{name}: snapshot replaced", flush=True)
    render_all()


if __name__ == "__main__":
    main(sys.argv[1:])
