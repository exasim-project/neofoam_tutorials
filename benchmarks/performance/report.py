# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 NeoFOAM authors

"""The charts of the documentation's performance pages: ``python report.py`` after the studies.

Reads the results of ``operators``, ``equations`` and ``fieldOperations`` and writes the snapshot
``doc/_generated/performance/``: a speed chart and a table per benchmark, and the stacked bars of
``time_step.html``.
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


def nanoseconds(results: pd.DataFrame) -> pd.DataFrame:
    """Nanoseconds per cell of one call on the largest mesh: operators x backends."""
    largest = results[results["cells"] == results["cells"].max()]
    times = largest.assign(ns=largest["seconds"] / largest["cells"] * 1e9)
    return times.pivot(index="block", columns="backend", values="ns")[list(BACKENDS)]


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


def _speed_group(label: str, speeds: pd.Series) -> str:
    """The bars of one row, on a logarithmic axis; *speeds*: million cells per second."""
    bars = "".join(
        f'<div class=nf-bar><i class="nf-{backend}" '
        f'style="width:{100 * math.log10(speed) / DECADES:.2f}%" title="{BACKENDS[backend]}"></i>'
        f"<span>{speed:.{0 if speed >= 10 else 1}f}</span></div>"
        for backend, speed in speeds.items()
    )
    return f"<b>{label}</b><div class=nf-axis>{bars}</div>"


def speed_chart(times: pd.DataFrame) -> str:
    """Million cells per second; *times*: nanoseconds per cell, rows x backends."""
    ticks = "".join(
        f'<span style="left:{100 * i / DECADES:.0f}%">{10**i:,}</span>' for i in range(DECADES + 1)
    )
    groups = [_speed_group(str(label), 1000 / row) for label, row in times.iterrows()]
    legend = "".join(
        f'<span><i class="nf-{backend}"></i>{label}</span>' for backend, label in BACKENDS.items()
    )
    return (
        f"<div class=nf-chart><div class=nf-legend>{legend}</div><div class=nf-grid>"
        f"<div></div><div class=nf-ticks>{ticks}</div>{''.join(groups)}</div></div>\n"
    )


def write(name: str, text: str) -> None:
    """Write *text* to the snapshot."""
    path = SNAPSHOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def main() -> None:
    steps = []
    for topic in ("equations", "fieldOperations"):
        results = read_topic(topic)
        times = nanoseconds(results).sort_values("pybFoam", ascending=False)
        steps.append(times.mul(results.groupby("block")["calls"].first(), axis=0))
        write(f"{topic}.html", speed_chart(times.drop(index=BOUNDARY, errors="ignore")))
        write(f"{topic}.csv", results.to_csv(index=False, float_format="%.4g"))
    write("time_step.html", time_chart(pd.concat(steps).sort_values("pybFoam", ascending=False)))

    operators = read_operators()
    scalar = [title for title, _, _ in PANELS if not title.startswith("vector")]
    write("operators.html", speed_chart(nanoseconds(operators).loc[scalar]))
    write("operators.csv", operators.to_csv(index=False, float_format="%.4g"))


if __name__ == "__main__":
    main()
