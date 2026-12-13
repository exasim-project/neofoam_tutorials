# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 NeoFOAM authors

"""Time and error of div, laplacian, grad and their combinations, OpenFOAM (pybFoam) against NeoN.

Every row of runs.csv runs the solver ``operator_benchmark.py`` on a mesh of mesh.csv (n^3
cells) with a div, a laplacian and a grad scheme. ``python study.py`` runs the study into
``results/work``: ``operators.csv``, ``convergence.png`` and ``performance.png``.
"""

from pathlib import Path
from typing import Annotated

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
benchmark = (
    from_template("case")
    | take(MESH, by="mesh")
    | patch("system/controlDict", {"executor": param("backend")})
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
    | run(*ENVIRONMENT, "python", SOLVER, outputs=["errors.csv", "telemetry/"])
).over("runs.csv")


def median_seconds(case: Path) -> pd.DataFrame:
    """The median duration of the ``<operator>.<form>`` spans in the case's ``telemetry``."""
    spans = pd.DataFrame(telemetry.load_spans(case))
    spans = spans[spans["name"].str.endswith((".explicit", ".implicit"))]
    spans[["operator", "form"]] = spans["name"].str.split(".", expand=True).to_numpy()
    duration = pd.to_datetime(spans["end_time"]) - pd.to_datetime(spans["start_time"])
    spans["seconds"] = duration.dt.total_seconds()
    return spans.groupby(["operator", "form"], as_index=False)["seconds"].median()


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
            if quantity == "l2_error":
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
    convergence: Annotated[Path, Out("convergence.png")],
    performance: Annotated[Path, Out("performance.png")],
) -> None:
    """Gather every run with its convergence order; plot error and time over the mesh."""
    results = pd.concat(
        pd.read_csv(Path(each["path"]) / "errors.csv")
        .merge(median_seconds(Path(each["path"])))
        .assign(**{key: each[key] for key in ("backend", *DEFAULT)})
        for each in runs
    )
    results["n"] = results["cells"].pow(1 / 3).round().astype(int)
    line = ["operator", *DEFAULT, "form", "backend"]
    results = results.sort_values([*line, "n"])
    ratios = results.groupby(line)[["l2_error", "n"]].shift()
    results["order"] = np.log(ratios["l2_error"] / results["l2_error"]) / np.log(
        results["n"] / ratios["n"]
    )
    results.to_csv(table, index=False)

    plot_panels(results, "seconds", "time per call [s]").savefig(performance, dpi=130)
    plot_panels(results, "l2_error", "L2 error against the analytical solution").savefig(
        convergence, dpi=130
    )


study = Study(meshes >> benchmark >> compare, base_dir=HERE)

if __name__ == "__main__":
    # one run at a time: parallel runs would share the cores and the GPU being timed
    study.run(HERE / "results" / "work", jobs=1)
