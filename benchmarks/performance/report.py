# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 NeoFOAM authors

"""The charts of the documentation's performance pages: ``python report.py`` after the studies.

Reads the results of ``operators``, ``equations`` and ``fieldOperations`` and writes the snapshot
``doc/_generated/performance/``: a chart of the speed on all meshes and a table per benchmark, and
the stacked bars of ``time_step.html``.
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
#: works on the boundary only: cells per second say nothing
BOUNDARY = "constrain HbyA"
#: the operators with an own colour in the stacked bars
COLOURS = 4
#: the axis of the speed charts ends at 10^4 million cells per second
DECADES = 4


def read_topic(topic: str) -> pd.DataFrame:
    """The times of ``equations`` or ``fieldOperations``, with the calls of a time step."""
    blocks = pd.read_csv(HERE / "blocks.csv").query("topic == @topic")[["block", "calls"]]
    results = pd.read_csv(HERE / topic / "results" / "work" / "blocks.csv").merge(blocks)
    wrong = results[~(results["difference"] < TOLERANCE)]
    if not wrong.empty:
        raise ValueError(f"not OpenFOAM's result:\n{wrong[['block', 'mesh', 'backend']]}")
    results["cells"] = results["mesh"].str.removeprefix("n").astype(int) ** 3
    results["calls"] = results["calls"].astype(int)
    results["block"] = results["block"].str.replace("_", " ")
    return results[["block", "cells", "backend", "seconds", "calls"]]


def read_operators() -> pd.DataFrame:
    """The times of the ``PANELS`` of ``operators``: the assembly, for grad the evaluation."""
    runs = pd.read_csv(HERE / "operators" / "results" / "work" / "operators.csv")
    runs["optimize"] = runs["optimize"].astype(str).str.lower()
    frames = []
    for title, operator, schemes in PANELS:
        form = "explicit" if operator.startswith("grad") else "implicit"
        selected = runs[(runs["operator"] == operator) & (runs["form"] == form)]
        for key, scheme in (DEFAULT | schemes).items():
            selected = selected[selected[key] == scheme]
        errors = selected.pivot(index="cells", columns="backend", values="l2_error")
        if not (errors.sub(errors["pybFoam"], axis=0).abs().max(axis=None) < TOLERANCE):
            raise ValueError(f"not OpenFOAM's error: {title}")
        frames.append(selected.assign(block=title, calls=1))
    return pd.concat(frames)[["block", "cells", "backend", "seconds", "calls"]]


def time_steps(results: pd.DataFrame) -> pd.DataFrame:
    """Nanoseconds per cell of a time step on the largest mesh: operators x backends."""
    largest = results[results["cells"] == results["cells"].max()]
    times = largest.assign(ns=largest["seconds"] * largest["calls"] / largest["cells"] * 1e9)
    return times.pivot(index="block", columns="backend", values="ns")[list(BACKENDS)]


def mesh_speeds(results: pd.DataFrame) -> pd.DataFrame:
    """Million cells per second: (operator, backend) x cells, the smallest mesh first."""
    speeds = results.assign(speed=results["cells"] / results["seconds"] / 1e6)
    return speeds.pivot(index=["block", "backend"], columns="cells", values="speed")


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
    legend = "".join(
        f'<span><i class="nf-s{i}"></i>{name}</span>' for i, name in enumerate(parts.index)
    )
    return (
        f"<div class=nf-chart><div class=nf-legend>{legend}</div>"
        f"<div class=nf-grid>{''.join(rows)}</div></div>\n"
    )


def _position(speed: float) -> float:
    """The place of *speed* on the logarithmic axis, in percent."""
    return 100 * math.log10(speed) / DECADES


def _number(speed: float) -> str:
    return f"{speed:,.{0 if speed >= 10 else 1}f}"


def _mesh_name(cells: int) -> str:
    return f"{round(cells ** (1 / 3))}³"


def _legend() -> str:
    return "".join(
        f'<span><i class="nf-{backend}"></i>{label}</span>' for backend, label in BACKENDS.items()
    )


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
        f"<div class=nf-chart><div class=nf-legend>{_legend()}</div><div class=nf-legend>"
        f"<span><s></s>smallest mesh ({smallest})</span>"
        f"<span><s class=nf-last></s>largest mesh ({largest}), also the bar and the number</span>"
        f"<span><u></u>slowest to fastest mesh</span></div><div class=nf-grid>"
        f"<div></div><div class=nf-ticks>{ticks}</div>{groups}</div></div>\n"
    )


def line_chart(speeds: pd.DataFrame) -> str:
    """The speed over the mesh size, a line per backend; *speeds*: backends x cells."""
    left, right, top, bottom = 50, 590, 12, 192
    columns = [
        left + 30 + i * (right - left - 60) / (speeds.shape[1] - 1) for i in range(speeds.shape[1])
    ]
    lines = [
        f'<line x1="{left}" x2="{right}" y1="{y}" y2="{y}"/>'
        f'<text x="{left - 8}" y="{y + 4}" text-anchor="end">{10**i:,}</text>'
        for i in range(DECADES)
        for y in [bottom - i * (bottom - top) // (DECADES - 1)]
    ]
    lines += [
        f'<text x="{x:.0f}" y="{bottom + 20}" text-anchor="middle">{_mesh_name(cells)}</text>'
        for x, cells in zip(columns, speeds.columns, strict=True)
    ]
    free = float("inf")  # the numbers must not overlap: from the lowest line upwards
    for backend, row in speeds.loc[list(BACKENDS)].sort_values(speeds.columns[-1]).iterrows():
        heights = [bottom - (bottom - top) * math.log10(v) / (DECADES - 1) for v in row]
        points = list(zip(columns, heights, strict=True))
        path = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
        lines.append(f'<g class="nf-{backend}"><polyline points="{path}"/>')
        lines += [
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5">'
            f"<title>{BACKENDS[backend]}, {_mesh_name(cells)}: {_number(speed)}</title></circle>"
            for (x, y), (cells, speed) in zip(points, row.items(), strict=True)
        ]
        free = min(points[-1][1], free - 14)
        lines.append("</g>")
        lines.append(
            f'<text class=nf-value x="{right - 20}" y="{free + 4:.1f}">{_number(row.iloc[-1])}'
            "</text>"
        )
    return (
        f"<div class=nf-chart><div class=nf-legend>{_legend()}</div>"
        f'<svg viewBox="0 0 620 220">{"".join(lines)}</svg></div>\n'
    )


def write(name: str, text: str) -> None:
    """Write *text* to the snapshot."""
    path = SNAPSHOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def main() -> None:
    operators, equations = read_operators(), read_topic("equations")
    fields = read_topic("fieldOperations")
    for name, results in (
        ("operators", operators),
        ("equations", equations),
        ("fieldOperations", fields),
    ):
        write(f"{name}.csv", results.to_csv(index=False, float_format="%.4g"))

    times = time_steps(pd.concat([equations, fields])).sort_values("pybFoam", ascending=False)
    turbulence = {"k": "turbulence (k and ω)", "omega": "turbulence (k and ω)"}
    parts = times.rename(index=turbulence).groupby(level=0).sum()
    write("time_step.html", time_chart(parts.sort_values("pybFoam", ascending=False)))
    for equation, speeds in mesh_speeds(equations).groupby("block"):
        write(f"{equation}.html", line_chart(speeds.droplevel("block")))
    slowest = [name for name in times.index if name in set(fields["block"]) - {BOUNDARY}]
    write("fieldOperations.html", range_chart(mesh_speeds(fields), slowest))
    scalar = [title for title, _, _ in PANELS if not title.startswith("vector")]
    write("operators.html", range_chart(mesh_speeds(operators), scalar))


if __name__ == "__main__":
    main()
