# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 NeoFOAM authors

"""Time and error of div, laplacian, grad and their combinations, OpenFOAM (pybFoam) against NeoN.

Every row of runs.csv runs the solver ``operator_benchmark.py`` on a mesh of mesh.csv (n^3
cells) with a div, a laplacian and a grad scheme; a row of parallel.csv runs it decomposed on
``np`` ranks. ``python study.py`` runs the study into ``results/work``: ``operators.csv``,
``equality.csv``, ``convergence.png`` and ``performance.png``. It stops when a decomposed run's
values are not the serial run's, unless the panel is a ``KNOWN_FAILURES`` entry: every value,
also of an operator and schemes that have no panel.
"""

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated, Any

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from neofoam import telemetry
from neofoam.tooling.casebuild import configs, from_template, param, patch, run, take
from neofoam.tooling.study import Out, Runs, Study
from neofoam.tools.block_mesh import BlockMeshDictConfig

HERE = Path(__file__).parent
CELLS = {BlockMeshDictConfig: {"blocks": [{"cells": [param("n"), param("n"), param("n")]}]}}
MESH = "constant/polyMesh/"
# the file, not `neofoam solver operatorBenchmark`: that needs this package installed, whose
# VoF plugins do not load on a NeoFOAM without neofoam.preprocess.cut_cell_iso
BACKENDS = {
    "pybFoam": "OpenFOAM (pybFoam)",
    "Serial": "NeoN Serial",
    "CPU": "NeoN CPU",
    "GPU": "NeoN GPU",
}
# a row of the plots: title, operator, and the columns of runs.csv that are not the DEFAULT ones
# (operators.csv has every combination that was run)
DEFAULT = {
    "div": "Gauss linear",
    "divV": "Gauss linear",
    "laplacian": "Gauss linear uncorrected",
    "grad": "Gauss linear",
    "optimize": "false",
}
UPWIND = {"div": "Gauss upwind", "divV": "Gauss upwind"}
LINEAR_UPWIND = {
    "div": "Gauss linearUpwind grad(T)",
    "divV": "Gauss linearUpwind grad(V)",
}
LIMITED = {"div": "Gauss limitedLinear 1", "divV": "Gauss linearUpwindV grad(V)"}
CORRECTED = {"laplacian": "Gauss linear corrected"}
CELL_LIMITED = {"grad": "cellLimited Gauss linear 1"}
FUSED = {"optimize": "true"}
PANELS: tuple[tuple[str, str, dict[str, str]], ...] = (
    ("div linear", "div", {}),
    ("div upwind", "div", UPWIND),
    ("div linearUpwind", "div", LINEAR_UPWIND),
    ("div limitedLinear 1", "div", LIMITED),
    ("laplacian uncorrected", "laplacian", {}),
    ("laplacian corrected", "laplacian", CORRECTED),
    ("grad linear", "grad", {}),
    ("grad cellLimited", "grad", CELL_LIMITED),
    ("div linear - laplacian", "divLaplacian", {}),
    ("div upwind - laplacian", "divLaplacian", UPWIND),
    ("div upwind - laplacian, fused", "divLaplacian", UPWIND | FUSED),
    ("div linearUpwind - laplacian", "divLaplacian", LINEAR_UPWIND),
    ("div linearUpwind - laplacian, fused", "divLaplacian", LINEAR_UPWIND | FUSED),
    ("ddt + div linear - laplacian", "ddtDivLaplacian", {}),
    ("vector: div linear", "divV", {}),
    ("vector: div upwind", "divV", UPWIND),
    ("vector: div linearUpwind", "divV", LINEAR_UPWIND),
    ("vector: div linearUpwindV", "divV", LIMITED),
    ("vector: laplacian uncorrected", "laplacianV", {}),
    ("vector: laplacian corrected", "laplacianV", CORRECTED),
    ("vector: grad linear", "gradV", {}),
    ("vector: grad cellLimited", "gradV", CELL_LIMITED),
    ("vector: div linear - laplacian", "divLaplacianV", {}),
)
#: decomposed values differ from serial ones by round-off: relative to the operator's peak
TOLERANCE = 1e-10
#: (panel, form, backend, np) whose decomposed values are not serial ones on the measured NeoN
KNOWN_FAILURES: set[tuple[str, str, str, int]] = set()
DIFFERENCE = ["mesh", "backend", *DEFAULT, "np", "operator", "form", "difference"]
EQUALITY = ["panel", "form", "backend", "np", "difference", "equal", "known"]
SOLVER = "{study_dir}/../../../src/neofoam_tutorials/solvers/operator_benchmark.py"
# Snakemake sets OMP_NUM_THREADS=1: without it NeoN's CPU executor takes every hardware thread.
# OpenFOAM's temporaries stay in the process (NeoN's are in its Umpire pool): by default malloc
# returns them to the system after each call, 3/4 of the time of fvm div - laplacian on 64^3.
ENVIRONMENT = (
    "env",
    "--unset=OMP_NUM_THREADS",
    "GLIBC_TUNABLES=glibc.malloc.mmap_threshold=4294967296:glibc.malloc.trim_threshold=8589934592",
)

meshes = (from_template("mesh") | configs(CELLS) | run("blockMesh", outputs=[MESH])).over(
    "mesh.csv"
)
case = (
    from_template("case")
    | take(MESH, by="mesh")
    | patch(
        "system/controlDict",
        {
            "executor": param("backend"),
            "writeValues": param("values"),
            "threads": param("threads"),
        },
    )
    | patch(
        "system/fvSchemes",
        {
            "gradSchemes.grad(T)": param("grad"),
            "gradSchemes.grad(V)": param("grad"),
            "divSchemes.div(phi,T)": param("div"),
            "divSchemes.div(phi,V)": param("divV"),
            "laplacianSchemes.default": param("laplacian"),
            "laplacianSchemes.laplacian(Gamma,T)": param("laplacian"),
            "laplacianSchemes.laplacian(Gamma,V)": param("laplacian"),
        },
    )
    | patch(
        "system/fvSolution",
        {"solvers.T.optimize": param("optimize"), "solvers.V.optimize": param("optimize")},
    )
)
OUTPUTS = ["errors.csv", "telemetry/", "values/"]
benchmark = (case | run(*ENVIRONMENT, "python", SOLVER, outputs=OUTPUTS)).over("runs.csv")
# OpenFOAM refuses -parallel on one rank: the decomposed runs have a table of their own
decomposed = (
    case
    | patch(
        "system/decomposeParDict",
        {"numberOfSubdomains": param("np"), "coeffs.n": param("subdomains")},
    )
    | run("decomposePar")
    | run(*ENVIRONMENT, "python", SOLVER, "-parallel", outputs=OUTPUTS, np=param("np"))
).over("parallel.csv")


def median_seconds(spans: pd.DataFrame) -> pd.DataFrame:
    """The median over the calls of the slowest rank's ``<operator>.<form>`` span."""
    spans = spans[spans["name"].str.endswith((".explicit", ".implicit"))].copy()
    spans["rank"] = [resource["attributes"]["mpi.rank"] for resource in spans["resource"]]
    spans = spans.sort_values("start_time")
    spans["call"] = spans.groupby(["rank", "name"]).cumcount()
    duration = pd.to_datetime(spans["end_time"]) - pd.to_datetime(spans["start_time"])
    spans["seconds"] = duration.dt.total_seconds()
    slowest = spans.groupby(["name", "call"], as_index=False)["seconds"].max()
    slowest[["operator", "form"]] = slowest["name"].str.split(".", expand=True).to_numpy()
    return slowest.groupby(["operator", "form"], as_index=False)["seconds"].median()


def merge_ranks(ranks: list[Mapping[str, Any]]) -> dict[str, Any]:
    """The values of all *ranks*, each cell at its global id ``cells``."""
    cells = np.concatenate([rank["cells"] for rank in ranks])
    order = np.argsort(cells)
    if not np.array_equal(cells[order], np.arange(len(cells))):
        raise ValueError(f"the ranks' cells are no permutation of 0..{len(cells) - 1}")
    keys = [key for key in ranks[0] if key != "cells"]
    return {key: np.concatenate([rank[key] for rank in ranks])[order] for key in keys}


def relative_difference(values: Any, reference: Any) -> float:
    """The largest difference of *values* from *reference*, relative to the largest of it."""
    return float(np.abs(values - reference).max() / np.abs(reference).max())


def read_values(path: Path) -> dict[str, Any]:
    """The values of a run's ``values/rank<N>.npz``, merged over the ranks."""
    ranks = sorted(path.glob("values/rank*.npz"), key=lambda file: int(file.stem[4:]))
    return merge_ranks([dict(np.load(file)) for file in ranks])


def differences(runs: pd.DataFrame) -> pd.DataFrame:
    """Each decomposed run's difference from the serial run of its mesh, backend and schemes."""
    written = runs[runs["values"].astype(str).str.lower() == "true"]
    same = ["mesh", "backend", *DEFAULT]
    pairs = written[written["np"] > 1].merge(written[written["np"] == 1], on=same)
    rows = []
    for _, pair in pairs.iterrows():
        serial = read_values(Path(pair["path_y"]))
        for key, values in read_values(Path(pair["path_x"])).items():
            operator, form = key.split(".")
            difference = relative_difference(values, serial[key])
            rows.append(
                {
                    **pair[same],
                    "np": pair["np_x"],
                    "operator": operator,
                    "form": form,
                    "difference": difference,
                }
            )
    return pd.DataFrame(rows, columns=DIFFERENCE)


def known_failure(row: Mapping[str, Any]) -> bool:
    """Whether the *row* of ``differences`` is in a panel of KNOWN_FAILURES."""
    return any(
        (title, row["form"], row["backend"], row["np"]) in KNOWN_FAILURES
        and row["operator"] == operator
        and all(row[key] == scheme for key, scheme in (DEFAULT | schemes).items())
        for title, operator, schemes in PANELS
    )


def wrong_values(difference: pd.DataFrame) -> pd.DataFrame:
    """The rows of ``differences``, of any operator and schemes, that are no serial values."""
    wrong = difference[~(difference["difference"] < TOLERANCE)]
    return wrong.loc[[not known_failure(row) for _, row in wrong.iterrows()]]


def equality_table(difference: pd.DataFrame) -> pd.DataFrame:
    """A row per PANELS entry, form, backend and np: the largest difference, if it is known."""
    rows = []
    for title, operator, schemes in PANELS:
        case = difference[difference["operator"] == operator]
        for key, scheme in (DEFAULT | schemes).items():
            case = case[case[key] == scheme]
        for (form, backend, ranks), group in case.groupby(["form", "backend", "np"]):
            largest = group["difference"].max()
            rows.append(
                {
                    "panel": title,
                    "form": form,
                    "backend": backend,
                    "np": ranks,
                    "difference": largest,
                    "equal": largest < TOLERANCE,
                    "known": (title, form, backend, ranks) in KNOWN_FAILURES,
                }
            )
    return pd.DataFrame(rows, columns=EQUALITY)


def plot_panels(results: pd.DataFrame, quantity: str, label: str) -> Figure:
    """*quantity* over the cells per direction: a row per entry of PANELS, a column per form."""
    cells = sorted(results["n"].unique())
    figure = Figure(figsize=(9, 2.5 * len(PANELS)), layout="constrained")
    axes = figure.subplots(len(PANELS), 2, sharex=True, sharey=True)
    for (title, operator, schemes), row in zip(PANELS, axes, strict=True):
        case = results[results["operator"] == operator]
        for key, scheme in (DEFAULT | schemes).items():
            case = case[case[key] == scheme]
        for form, axis in zip(("explicit", "implicit"), row, strict=True):
            panel = case[case["form"] == form]
            axis.set_title(f"{title}, {form}")
            if panel.empty:  # grad has no implicit, ddt no explicit form
                axis.set_visible(False)
                continue
            for i, (backend, name) in enumerate(BACKENDS.items()):
                line = panel[panel["backend"] == backend]
                # markers shrink from backend to backend: lines that coincide stay visible
                axis.loglog(
                    line["n"], line[quantity], marker="o", markersize=14 - 3.5 * i, label=name
                )
            if quantity == "l2_error" and not line.empty:  # a study of some backends
                for order, style in ((1, "k--"), (2, "k:")):
                    slope = line[quantity].iloc[0] * (cells[0] / np.array(cells)) ** order
                    axis.loglog(cells, slope, style, label=f"order {order}")
            axis.set_xticks(cells, [f"{n}³" for n in cells])
            axis.minorticks_off()
            axis.grid(alpha=0.3)
    figure.supxlabel("cells")
    figure.supylabel(label)
    figure.legend(*axes[0][0].get_legend_handles_labels(), loc="outside upper center", ncols=3)
    return figure


def compare(
    runs: Annotated[Runs, "errors.csv"],
    table: Annotated[Path, Out("operators.csv")],
    equality: Annotated[Path, Out("equality.csv")],
    convergence: Annotated[Path, Out("convergence.png")],
    performance: Annotated[Path, Out("performance.png")],
) -> None:
    """Gather every run with its convergence order; plot error and time over the mesh.

    Stops when a decomposed run's values are not the serial run's (Snakemake then removes them).
    """
    for each in runs:
        each.setdefault("np", 1)  # runs.csv's runs are serial
    results = pd.concat(
        pd.read_csv(Path(each["path"]) / "errors.csv")
        .merge(median_seconds(pd.DataFrame(telemetry.load_spans(each["path"]))))
        .assign(**{key: each[key] for key in ("backend", "np", "threads", *DEFAULT)})
        for each in runs
    )
    results["n"] = results["cells"].pow(1 / 3).round().astype(int)
    line = ["operator", *DEFAULT, "form", "backend", "np", "threads"]
    results = results.sort_values([*line, "n"])
    ratios = results.groupby(line)[["l2_error", "n"]].shift()
    results["order"] = np.log(ratios["l2_error"] / results["l2_error"]) / np.log(
        results["n"] / ratios["n"]
    )
    results.to_csv(table, index=False)
    difference = differences(pd.DataFrame(runs).astype({"np": int}))
    if difference.empty:
        print("no decomposed run wrote values: nothing to compare with the serial runs")
    equality_table(difference).to_csv(equality, index=False)

    serial = results[results["np"] == 1]
    plot_panels(serial, "seconds", "time per call [s]").savefig(performance, dpi=130)
    plot_panels(serial, "l2_error", "L2 error against the analytical solution").savefig(
        convergence, dpi=130
    )
    wrong = wrong_values(difference)
    if not wrong.empty:
        raise ValueError(f"decomposed values are not the serial ones:\n{wrong.to_string()}")


study = Study(meshes >> (benchmark & decomposed) >> compare, base_dir=HERE)

if __name__ == "__main__":
    # one run at a time: parallel runs would share the cores and the GPU being timed. jobs
    # are the cores of the largest run; the profile's resource lets Snakemake start one run.
    os.environ["SNAKEMAKE_PROFILE"] = str(HERE / "profile")
    # OpenMPI binds up to 2 ranks to a core each: the CPU executor's threads would share it
    os.environ["OMPI_MCA_hwloc_base_binding_policy"] = "none"
    study.run(HERE / "results" / "work", jobs=8)
