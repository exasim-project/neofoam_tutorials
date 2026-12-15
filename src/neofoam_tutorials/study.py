"""A benchmark's study: the case meshed per row of ``mesh.csv``, solved per row of ``runs.csv``.

``benchmarks/<category>/<name>/study.py`` builds its study from :func:`meshes` and
:func:`solve` (NeoFOAM's ``neofoam.tooling.study``); its ``compare`` gathers the runs into
``results.csv`` and ``histories.csv`` with :func:`gather`. :func:`main` is the program::

    python study.py [--smoke] [--where COLUMN=VALUE] [-j N]

It runs the rows of ``runs.csv`` (``smoke.csv`` with ``--smoke``) into ``results/work``.
"""

from __future__ import annotations

import argparse
import csv
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import pandas as pd
from neofoam.tooling.casebuild import configs, from_template, patch, run, take
from neofoam.tooling.casebuild.workflow import Runs, Workflow
from neofoam.tooling.study import Study
from neofoam.tools.block_mesh import BlockMeshDictConfig

#: NeoFOAM's postProcess "no data" sentinel (``neofoam.postprocess.GREAT``): read as NaN
GREAT = 1.0e15
#: what a run takes from its mesh: the mesh and the initial fields of the preprocess tools
MESH = ("constant/polyMesh/", "0/")


def meshes(cells: Mapping[str, Any], outputs: Sequence[str] = ()) -> Workflow:
    """The case meshed and initialised (``neofoam preprocess``) once per row of ``mesh.csv``.

    *cells* is laid over ``system/blockMeshDict`` (its ``blocks``, with ``param`` values);
    *outputs* are more folders the preprocess tools write, for the runs to take. Example::

        meshes({"blocks": [{"cells": [param("n"), 1, param("n")]}]})
    """
    return (
        from_template("case")
        | configs({BlockMeshDictConfig: cells})
        | run("neofoam", "preprocess", ".", outputs=[*MESH, *outputs])
    ).over("mesh.csv")


def solve(
    solver: str, patches: Mapping[str, Mapping[str, Any]], table: str, takes: Sequence[str] = ()
) -> Workflow:
    """``neofoam solver <solver>`` once per row of *table*, on the mesh of its ``mesh`` column.

    *patches* maps a case file to the entries a row sets (``param`` values); the log is
    ``log.solver``. The runs are named ``runs`` whichever *table* they come from, so a
    smoke run reuses the full run's cases. Example::

        solve("incompressibleVoFNeoN", {"system/controlDict": {"executor": param("executor")}},
              "runs.csv")
    """
    pipeline = from_template("case")
    for path in (*MESH, *takes):
        pipeline = pipeline | take(path, by="mesh")
    for file, entries in patches.items():
        pipeline = pipeline | patch(file, dict(entries))
    solving = run("neofoam", "solver", solver, log="log.solver", outputs=["log.solver"])
    return (pipeline | solving).over(table, name="runs")


def selected(table: Path, where: Sequence[str]) -> list[dict[str, str]]:
    """The rows of the CSV *table* whose cells match every ``COLUMN=VALUE`` of *where*.

    Example::

        selected(Path("runs.csv"), ["method=MULES"])
    """
    with table.open(newline="") as file:
        rows = list(csv.DictReader(file))
    for condition in where:
        column, value = condition.split("=", 1)
        rows = [row for row in rows if row[column] == value]
    return rows


def main(study: Callable[[str], Study], here: Path, argv: Sequence[str] | None = None) -> None:
    """Run *study* (made from a table's path) on ``runs.csv`` or ``smoke.csv`` of *here*.

    ``--where COLUMN=VALUE`` (repeatable) keeps the matching rows; they are written to
    ``results/runs.csv`` first. Example (the end of a benchmark's ``study.py``)::

        if __name__ == "__main__":
            main(study, HERE)
    """
    parser = argparse.ArgumentParser(prog="python study.py")
    parser.add_argument("--smoke", action="store_true", help="run the rows of smoke.csv")
    parser.add_argument("--where", action="append", default=[], metavar="COLUMN=VALUE")
    parser.add_argument("-j", "-c", "--jobs", type=int, default=4, help="Snakemake cores")
    args = parser.parse_args(argv)
    table = here / ("smoke.csv" if args.smoke else "runs.csv")
    if args.where:
        rows = selected(table, args.where)
        if not rows:
            parser.error(f"no row of {table.name} matches {args.where}")
        table = here / "results" / "runs.csv"
        table.parent.mkdir(parents=True, exist_ok=True)
        with table.open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    study(str(table)).run(here / "results" / "work", jobs=args.jobs)


def read_table(path: Path) -> pd.DataFrame:
    """A function object's whole ``.dat`` (the header's last ``#`` line names the columns)."""
    lines = [line for line in path.read_text().splitlines() if line.strip()]
    header = [line for line in lines if line.startswith("#")][-1].lstrip("#").split()
    rows = [[float(v) for v in line.split()] for line in lines if not line.startswith("#")]
    return pd.DataFrame(rows, columns=header)


def read_post_process(path: Path) -> pd.DataFrame:
    """A NeoFOAM ``postProcess`` CSV, ``time`` renamed ``Time`` and its sentinels NaN."""
    table = pd.read_csv(path, float_precision="round_trip").rename(columns={"time": "Time"})
    values = table.drop(columns="Time")
    table[values.columns] = values.mask(values.abs() >= GREAT)
    return table


def _merge(history: pd.DataFrame, table: pd.DataFrame) -> pd.DataFrame:
    """``history`` and ``table`` on their times (12 significant digits, as NeoFOAM's CSV
    writes them); a column of ``table`` replaces ``history``'s of the same name."""
    table = table.assign(Time=[float(f"{t:.12g}") for t in table["Time"]]).set_index("Time")
    index = history.index.union(table.index)
    history, table = history.reindex(index), table.reindex(index)
    for column in table.columns:
        history[column] = table[column].combine_first(history.get(column, table[column]))
    return history


def merged(case: Path, tables: Sequence[str | pd.DataFrame]) -> pd.DataFrame:
    """The case's *tables* merged on the time; a later table's column replaces an earlier one.

    A table is a path in the case (a ``postProcess`` ``.csv`` or a function-object
    ``.dat``) or a table with a ``Time`` column. Example::

        merged(case, ["postProcessing/maxU.csv", "postProcessing/water.csv"])
    """
    history = pd.DataFrame(index=pd.Index([], name="Time", dtype=float))
    for table in tables:
        if not isinstance(table, pd.DataFrame):
            path = case / table
            table = read_post_process(path) if path.suffix == ".csv" else read_table(path)
        history = _merge(history, table)
    return history.reset_index()


def stacked(
    runs: Runs, labels: Sequence[str], table: Callable[[Path], pd.DataFrame]
) -> pd.DataFrame:
    """*table* of every run, below each other: ``case`` and the runs' *labels* columns first.

    Example::

        stacked(runs, ["mesh", "executor"], lambda case: pd.read_csv(case / "profile.csv"))
    """
    frames = []
    for each in runs:
        variant = {"case": each["id"], **{label: each[label] for label in labels}}
        frame = table(Path(each["path"]))
        frames.append(frame.assign(**variant)[[*variant, *frame.columns]])
    return pd.concat(frames, ignore_index=True)


def gather(
    runs: Runs,
    labels: Sequence[str],
    history: Callable[[Path], pd.DataFrame],
    results: Path,
    histories: Path,
) -> None:
    """``results.csv``: a row per run, its *labels* and the last row of its *history*.

    *histories* gets every row of every history. Use it in a benchmark's ``compare``::

        gather(runs, ["mesh", "executor"], history, results, histories)
    """
    table = stacked(runs, labels, history)
    table.to_csv(histories, index=False, float_format="%.17g")
    last = table.groupby("case", sort=False).tail(1)
    last.to_csv(results, index=False, float_format="%.17g")


def time_directories(case: Path) -> list[Path]:
    """The case's time directories, in time order."""
    times = []
    for entry in case.iterdir():
        try:
            times.append((float(entry.name), entry))
        except ValueError:
            continue
    return [entry for _, entry in sorted(times)]
