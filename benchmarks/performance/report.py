# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 NeoFOAM authors

"""The charts of the documentation's performance page: ``python report.py`` after the studies.

Reads ``results/work/blocks.csv`` of ``equations`` and ``fieldOperations`` and writes the snapshot
``doc/_generated/performance/``: ``results.csv``, ``time.html`` (a stacked bar per backend) and
``speed.html`` (cells per second of every operator), both for the largest mesh.
"""

import math
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
SNAPSHOT = HERE.parents[1] / "doc" / "_generated" / "performance"
TOPICS = ("equations", "fieldOperations")
BACKENDS = {
    "pybFoam": "OpenFOAM",
    "Serial": "NeoN Serial",
    "CPU": "NeoN CPU",
    "GPU": "NeoN GPU",
}
#: above the round-off of the operators
TOLERANCE = 1e-6
#: works on the boundary only: cells per second say nothing
BOUNDARY = "constrain_HbyA"
#: the operators with an own colour in the stacked bars
COLOURS = 4
#: the axis of the speed chart ends at 10^4 million cells per second
DECADES = 4


def read_results() -> pd.DataFrame:
    """All measured times with the nanoseconds per cell of a time step, the slowest first."""
    blocks = pd.read_csv(HERE / "blocks.csv")
    results = pd.concat(
        pd.read_csv(HERE / topic / "results" / "work" / "blocks.csv").assign(topic=topic)
        for topic in TOPICS
    ).merge(blocks, on=["topic", "block"])
    wrong = results[~(results["difference"] < TOLERANCE)]
    if not wrong.empty:
        raise ValueError(f"not OpenFOAM's result:\n{wrong[['block', 'mesh', 'backend']]}")
    results["cells"] = results["mesh"].str.removeprefix("n").astype(int) ** 3
    results["calls"] = results["calls"].astype(int)
    results["ns_per_cell"] = results["seconds"] * results["calls"] / results["cells"] * 1e9
    columns = ["block", "cells", "backend", "seconds", "calls", "ns_per_cell"]
    return results.sort_values(["cells", "ns_per_cell"], ascending=False)[columns]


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
        f"<div class=nf-grid>{''.join(rows)}</div></div>"
    )


def _speed_group(label: str, unit: str, speeds: pd.Series) -> str:
    """The bars of one operator, on a logarithmic axis; *speeds*: million cells per second."""
    bars = "".join(
        f'<div class=nf-bar><i class="nf-{backend}" '
        f'style="width:{100 * math.log10(speed) / DECADES:.2f}%" title="{BACKENDS[backend]}"></i>'
        f"<span>{speed:.{0 if speed >= 10 else 1}f}</span></div>"
        for backend, speed in speeds.items()
    )
    return f"<div><b>{label}</b><small>{unit}</small></div><div class=nf-axis>{bars}</div>"


def speed_chart(times: pd.DataFrame, calls: pd.Series) -> str:
    """Million cells per second of every operator; *times* and *calls* are those of a time step."""
    ticks = "".join(
        f'<span style="left:{100 * i / DECADES:.0f}%">{10**i:,}</span>' for i in range(DECADES + 1)
    )
    groups = [_speed_group("all operators", "one time step", 1000 / times.sum())]
    groups += [
        _speed_group(name, "one call", 1000 * calls[name] / times.loc[name])
        for name in times.index
        if name != BOUNDARY.replace("_", " ")
    ]
    legend = "".join(
        f'<span><i class="nf-{backend}"></i>{label}</span>' for backend, label in BACKENDS.items()
    )
    return (
        f"<div class=nf-chart><div class=nf-legend>{legend}</div><div class=nf-grid>"
        f"<div></div><div class=nf-ticks>{ticks}</div>{''.join(groups)}</div></div>"
    )


def main() -> None:
    results = read_results()
    largest = results[results["cells"] == results["cells"].max()]
    largest = largest.assign(block=largest["block"].str.replace("_", " "))
    times = largest.pivot(index="block", columns="backend", values="ns_per_cell")[list(BACKENDS)]
    times = times.sort_values("pybFoam", ascending=False)
    SNAPSHOT.mkdir(parents=True, exist_ok=True)
    results.to_csv(SNAPSHOT / "results.csv", index=False, float_format="%.4g")
    (SNAPSHOT / "time.html").write_text(time_chart(times) + "\n")
    calls = largest.groupby("block")["calls"].first()
    (SNAPSHOT / "speed.html").write_text(speed_chart(times, calls) + "\n")
    print(f"{SNAPSHOT}: {', '.join(f'{b} {t:.0f} ns' for b, t in times.sum().items())}")


if __name__ == "__main__":
    main()
