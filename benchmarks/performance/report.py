# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 NeoFOAM authors

"""The charts of the documentation's performance pages: ``python report.py`` after the studies.

Reads the results of ``operators``, ``equations`` and ``fieldOperations`` and writes the snapshot
``doc/_generated/performance/``: a chart of the speed on all meshes and a table per benchmark, and
the stacked bars of ``time_step.html``; for the operators on several MPI ranks the speed-up chart
``scaling.html`` with its table, the weak-scaling pair and the equality of ranks and serial.
"""

import math
from pathlib import Path

import pandas as pd
from operators.study import DEFAULT, PANELS

HERE = Path(__file__).parent
SNAPSHOT = HERE.parents[1] / "doc" / "_generated" / "performance"
BACKENDS = {
    "pybFoam": "OpenFOAM",
    "Serial": "NeoN Serial",
    "CPU": "NeoN CPU",
    "GPU": "NeoN GPU",
}
#: above the round-off of the operators
TOLERANCE = 1e-6
#: the operators with an own colour in the stacked bars
COLOURS = 4
#: the axis of the speed charts ends at 10^4 million cells per second
DECADES = 4
#: the MPI ranks of the scaling charts, and the weak-scaling pair: (n, np) with n^3/np cells a rank
RANKS = (1, 2, 4, 8)
WEAK = ((64, 1), (128, 8))
#: the title of a backend's scaling chart: the GPU's ranks share the one GPU of the machine
SCALING_LABELS = {
    "Serial": "NeoN Serial, a core per rank",
    "CPU": "NeoN CPU, 8 cores shared by the ranks",
    "GPU": "NeoN GPU, shared single GPU",
}


def read_topic(topic: str) -> pd.DataFrame:
    """The times of ``equations`` or ``fieldOperations``, with the calls of a time step."""
    blocks = pd.read_csv(HERE / "blocks.csv").query("topic == @topic")[["block", "calls"]]
    results = pd.read_csv(HERE / topic / "results" / "work" / "blocks.csv").merge(blocks)
    wrong = results[~(results["difference"] < TOLERANCE)]
    if not wrong.empty:
        raise ValueError(f"not OpenFOAM's result:\n{wrong[['block', 'mesh', 'backend']]}")
    results["cells"] = results["mesh"].str.removeprefix("n").astype(int) ** 3
    results["block"] = results["block"].str.replace("_", " ")
    return results[["block", "cells", "backend", "seconds", "calls"]]


def _panels(runs: pd.DataFrame) -> pd.DataFrame:
    """The rows of the ``PANELS``: the assembly, for grad the evaluation, as ``block``."""
    frames = []
    for title, operator, schemes in PANELS:
        form = "explicit" if operator.startswith("grad") else "implicit"
        selected = runs[(runs["operator"] == operator) & (runs["form"] == form)]
        for key, scheme in (DEFAULT | schemes).items():
            selected = selected[selected[key] == scheme]
        frames.append(selected.assign(block=title, calls=1))
    return pd.concat(frames)


def read_operators() -> pd.DataFrame:
    """The serial times of the ``PANELS`` of ``operators`` on the meshes OpenFOAM ran."""
    runs = pd.read_csv(HERE / "operators" / "results" / "work" / "operators.csv")
    runs["optimize"] = runs["optimize"].astype(str).str.lower()
    runs = runs[(runs["np"] == 1) & runs["cells"].isin(runs.query("backend == 'pybFoam'")["cells"])]
    results = _panels(runs)
    for title, selected in results.groupby("block"):
        errors = selected.pivot(index="cells", columns="backend", values="l2_error")
        if not (errors.sub(errors["pybFoam"], axis=0).abs().max(axis=None) < TOLERANCE):
            raise ValueError(f"not OpenFOAM's error: {title}")
    return results[["block", "cells", "backend", "seconds", "calls"]]


def read_scaling() -> pd.DataFrame:
    """Speed-up and efficiency of the ``PANELS`` of NeoN over the ranks, per backend and mesh."""
    runs = pd.read_csv(HERE / "operators" / "results" / "work" / "operators.csv")
    runs["optimize"] = runs["optimize"].astype(str).str.lower()
    runs = _panels(runs[runs["backend"] != "pybFoam"])
    runs = runs[runs["cells"].isin(runs.query("np > 1")["cells"])]
    keys = ["backend", "block", "cells"]
    serial = runs[runs["np"] == 1].set_index(keys)["seconds"].rename("serial")
    runs = runs.join(serial, on=keys)
    runs["speedup"] = runs["serial"] / runs["seconds"]
    runs["efficiency"] = runs["speedup"] / runs["np"]
    return runs[[*keys, "np", "threads", "seconds", "speedup", "efficiency"]]


def weak_scaling(scaling: pd.DataFrame) -> pd.DataFrame:
    """The time of the ``WEAK`` pair per backend and block, and its efficiency."""
    times = {
        f"{n}³ on {ranks}": scaling[
            (scaling["cells"] == n**3) & (scaling["np"] == ranks)
        ].set_index(["backend", "block"])["seconds"]
        for n, ranks in WEAK
    }
    pair = pd.DataFrame(times).dropna()  # the GPU runs on up to 4 ranks
    pair["efficiency"] = pair.iloc[:, 0] / pair.iloc[:, 1]
    return pair


def read_equality() -> pd.DataFrame:
    """The largest difference of ranks from serial: (panel, form, backend) x np."""
    equality = pd.read_csv(HERE / "operators" / "results" / "work" / "equality.csv")
    return equality.pivot(index=["panel", "form", "backend"], columns="np", values="difference")


def time_steps(results: pd.DataFrame) -> pd.DataFrame:
    """Nanoseconds per cell of a time step on the largest mesh: operators x backends."""
    largest = results[results["cells"] == results["cells"].max()]
    times = largest.assign(ns=largest["seconds"] * largest["calls"] / largest["cells"] * 1e9)
    return times.pivot(index="block", columns="backend", values="ns")[list(BACKENDS)]


def mesh_speeds(results: pd.DataFrame) -> pd.DataFrame:
    """Million cells per second: (operator, backend) x cells, the smallest mesh first."""
    speeds = results.assign(speed=results["cells"] / results["seconds"] / 1e6)
    return speeds.pivot(index=["block", "backend"], columns="cells", values="speed")


def _legend(labels: dict[str, str]) -> str:
    """The colours; *labels*: CSS class (without ``nf-``) to text."""
    entries = (f'<span><i class="nf-{key}"></i>{label}</span>' for key, label in labels.items())
    return f"<div class=nf-legend>{''.join(entries)}</div>"


def _bar(parts: pd.Series, longest: float) -> str:
    """The segments of one stacked bar; *longest* is the time of the full width."""
    return "".join(
        f'<i class="nf-s{i}" style="width:{100 * time / longest:.2f}%" '
        f'title="{name}: {time:.1f} ns ({time / parts.sum():.0%})"></i>'
        for i, (name, time) in enumerate(parts.items())
    )


def time_chart(times: pd.DataFrame) -> str:
    """A stacked bar per backend: what a time step costs per cell; *times*: operators x backends."""
    parts = times.iloc[:COLOURS].copy()
    parts.loc["other operators"] = times.iloc[COLOURS:].sum()
    totals = times.sum()
    rows = [
        f"<b>{label}</b><div class=nf-bar>{_bar(parts[backend], 1.25 * totals.max())}"
        f"<span>{totals[backend]:.0f} ns</span></div>"
        for backend, label in BACKENDS.items()
    ]
    zoom = math.floor(totals.max() / totals["GPU"] / 5) * 5
    rows.append(
        f"<small>NeoN GPU, {zoom}× enlarged</small><div class=nf-bar>"
        f"{_bar(parts['GPU'], 1.25 * totals.max() / zoom)}</div>"
    )
    legend = _legend({f"s{i}": name for i, name in enumerate(parts.index)})
    return f"<div class=nf-chart>{legend}<div class=nf-grid>{''.join(rows)}</div></div>\n"


def _position(speed: float) -> float:
    """The place of *speed* on the logarithmic axis, in percent."""
    return 100 * math.log10(speed) / DECADES


def _number(speed: float) -> str:
    return f"{speed:,.{0 if speed >= 10 else 1}f}"


def _mesh_name(cells: int) -> str:
    return f"{round(cells ** (1 / 3))}³"


def _range_bar(backend: str, speeds: pd.Series) -> str:
    """The bar of the largest mesh with the range of all meshes; *speeds*: smallest mesh first."""
    low, high = _position(speeds.min()), _position(speeds.max())
    smallest, largest = _position(speeds.iloc[0]), _position(speeds.iloc[-1])
    values = ", ".join(f"{_mesh_name(n)}: {_number(speed)}" for n, speed in speeds.items())
    return (
        f'<div class=nf-range title="{BACKENDS[backend]}, {values}">'
        f'<i class="nf-{backend}" style="width:{largest:.2f}%"></i>'
        f'<u style="left:{low:.2f}%;width:{high - low:.2f}%"></u>'
        f'<s style="left:{smallest:.2f}%"></s><s class=nf-last style="left:{largest:.2f}%"></s>'
        f'<span style="left:{high:.2f}%">{_number(speeds.iloc[-1])}</span></div>'
    )


def range_chart(speeds: pd.DataFrame, names: list[str]) -> str:
    """Bars with the range over the meshes, for the many operators *names* of a benchmark."""
    ticks = "".join(
        f'<span style="left:{100 * i / DECADES:.0f}%">{10**i:,}</span>' for i in range(DECADES + 1)
    )
    groups = "".join(
        f"<b>{name}</b><div class=nf-axis>"
        f"{''.join(_range_bar(b, speeds.loc[(name, b)]) for b in BACKENDS)}</div>"
        for name in names
    )
    smallest, largest = (_mesh_name(n) for n in (speeds.columns[0], speeds.columns[-1]))
    return (
        f"<div class=nf-chart>{_legend(BACKENDS)}<div class=nf-legend>"
        f"<span><s></s>smallest mesh ({smallest})</span>"
        f"<span><s class=nf-last></s>largest mesh ({largest}), also the bar and the number</span>"
        f"<span><u></u>slowest to fastest mesh</span></div><div class=nf-grid>"
        f"<div></div><div class=nf-ticks>{ticks}</div>{groups}</div></div>\n"
    )


def line_chart(speeds: pd.DataFrame) -> str:
    """The speed over the mesh size, a line per backend; *speeds*: backends x cells."""
    columns = [80 + 480 * i / (speeds.shape[1] - 1) for i in range(speeds.shape[1])]
    lines = [  # a decade is 60 high
        f'<line x1="50" x2="590" y1="{y}" y2="{y}"/>'
        f'<text x="42" y="{y + 4}" text-anchor="end">{10**i:,}</text>'
        for i, y in enumerate((192, 132, 72, 12))
    ]
    lines += [
        f'<text x="{x:.0f}" y="212" text-anchor="middle">{_mesh_name(cells)}</text>'
        for x, cells in zip(columns, speeds.columns, strict=True)
    ]
    free = float("inf")  # the numbers must not overlap: from the lowest line upwards
    for backend, row in speeds.loc[list(BACKENDS)].sort_values(speeds.columns[-1]).iterrows():
        heights = [192 - 60 * math.log10(speed) for speed in row]
        path = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(columns, heights, strict=True))
        circles = "".join(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5">'
            f"<title>{BACKENDS[backend]}, {_mesh_name(cells)}: {_number(speed)}</title></circle>"
            for x, y, (cells, speed) in zip(columns, heights, row.items(), strict=True)
        )
        free = min(heights[-1], free - 14)
        lines.append(
            f'<g class="nf-{backend}"><polyline points="{path}"/>{circles}</g>'
            f'<text class=nf-value x="570" y="{free + 4:.1f}">{_number(row.iloc[-1])}</text>'
        )
    return (
        f"<div class=nf-chart>{_legend(BACKENDS)}"
        f'<svg viewBox="0 0 620 220">{"".join(lines)}</svg></div>\n'
    )


def _log2_position(value: float, low: float, high: float, length: float) -> float:
    """The place of *value* on a base-2 logarithmic axis from *low* to *high* of *length*."""
    clipped = min(max(value, low), high)
    return length * math.log2(clipped / low) / math.log2(high / low)


def _scaling_panel(title: str, speedups: pd.DataFrame, left: float, top: float) -> str:
    """One panel of the scaling chart: a line per mesh, *speedups*: cells x np."""
    width, height, low = 240.0, 120.0, 0.25
    x = {ranks: left + _log2_position(ranks, 1, RANKS[-1], width) for ranks in RANKS}

    def y(speedup: float) -> float:
        return top + height - _log2_position(speedup, low, RANKS[-1], height)

    parts = [f'<text x="{left}" y="{top - 8}">{title}</text>']
    parts += [
        f'<line x1="{left}" x2="{left + width}" y1="{y(s):.1f}" y2="{y(s):.1f}"/>'
        f'<text x="{left - 6}" y="{y(s) + 4:.1f}" text-anchor="end">{s:g}</text>'
        for s in (low, 1, RANKS[-1])
    ]
    parts += [
        f'<text x="{x[r]:.1f}" y="{top + height + 16}" text-anchor="middle">{r}</text>'
        for r in RANKS
    ]
    ideal = " ".join(f"{x[r]:.1f},{y(r):.1f}" for r in RANKS)
    parts.append(f'<polyline class=nf-ideal points="{ideal}"/>')
    for i, (cells, row) in enumerate(speedups.iterrows()):
        points = [(x[r], y(s), r, s) for r, s in row.dropna().items()]
        path = " ".join(f"{px:.1f},{py:.1f}" for px, py, _, _ in points)
        circles = "".join(
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.5"><title>{_mesh_name(cells)}, '
            f"{r} ranks: {s:.2f}×</title></circle>"
            for px, py, r, s in points
        )
        parts.append(f'<g class="nf-s{i}"><polyline points="{path}"/>{circles}</g>')
    return "".join(parts)


def scaling_chart(scaling: pd.DataFrame, names: list[str], backend: str) -> str:
    """Speed-up of *backend* over the MPI ranks, a panel per name of *names*, a line per mesh."""
    scaling = scaling[scaling["backend"] == backend]
    columns, cell_width, cell_height = 2, 310, 170
    panels = [
        _scaling_panel(
            name,
            scaling[scaling["block"] == name].pivot(index="cells", columns="np", values="speedup"),
            50 + cell_width * (i % columns),
            24 + cell_height * (i // columns),
        )
        for i, name in enumerate(names)
    ]
    meshes = sorted(scaling["cells"].unique())
    legend = _legend({f"s{i}": _mesh_name(cells) for i, cells in enumerate(meshes)})
    rows = math.ceil(len(names) / columns)
    return (
        f"<div class=nf-chart><b>{SCALING_LABELS[backend]}</b>{legend}"
        "<small>speed-up over the MPI ranks, against 1 rank; "
        f'dashed: ideal</small><svg viewBox="0 0 {50 + cell_width * columns} '
        f'{24 + cell_height * rows}">{"".join(panels)}</svg></div>\n'
    )


def main() -> None:
    equations, fields = read_topic("equations"), read_topic("fieldOperations")
    operators = read_operators()
    charts = {}

    times = time_steps(pd.concat([equations, fields])).sort_values("pybFoam", ascending=False)
    turbulence = {"k": "turbulence (k and ω)", "omega": "turbulence (k and ω)"}
    parts = times.rename(index=turbulence).groupby(level=0).sum()
    charts["time_step"] = time_chart(parts.sort_values("pybFoam", ascending=False))
    for equation, speeds in mesh_speeds(equations).groupby("block"):
        charts[equation] = line_chart(speeds.droplevel("block"))
    # constrain HbyA works on the boundary only: cells per second say nothing
    slowest = [name for name in times.index if name in set(fields["block"]) - {"constrain HbyA"}]
    charts["fieldOperations"] = range_chart(mesh_speeds(fields), slowest)
    scalar = [title for title, _, _ in PANELS if not title.startswith("vector")]
    charts["operators"] = range_chart(mesh_speeds(operators), scalar)

    scaling = read_scaling()
    charts["scaling"] = "".join(scaling_chart(scaling, scalar, b) for b in SCALING_LABELS)

    for name, chart in charts.items():
        (SNAPSHOT / f"{name}.html").write_text(chart)
    weak_scaling(scaling).to_csv(SNAPSHOT / "weak_scaling.csv", float_format="%.4g")
    read_equality().to_csv(SNAPSHOT / "equality.csv", float_format="%.2g")
    tables = {
        "operators": operators,
        "equations": equations,
        "fieldOperations": fields,
        "scaling": scaling,
    }
    for name, results in tables.items():
        results.to_csv(SNAPSHOT / f"{name}.csv", index=False, float_format="%.4g")


if __name__ == "__main__":
    main()
