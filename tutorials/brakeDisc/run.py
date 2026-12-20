"""Find the lightest brake disc for every temperature limit, and how safe it is, with GEMSEO.

    python tutorials/brakeDisc/run.py [--smoke]

solves about 160 discs, four at a time, and writes tables, ``summary.json`` and the plots to
``results/tutorials/brakeDisc/``. Solved discs are kept: a second run only solves what is
missing. Remove the folder to start again.
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import pandas as pd
from brake import DIMENSIONS, Brake
from plots import draw
from study import (
    LIMITED,
    OUTPUTS,
    bounds,
    conditions,
    evenly,
    largest_errors,
    learn,
    lightest,
    predict,
    ranking,
    solve,
    solve_at,
)

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parents[1] / "results" / "tutorials" / HERE.name
#: the temperature limits of the trade-off curve, over the start disc's temperature [K]
STEPS = (-12.0, -8.0, -4.0, 0.0, 4.0, 8.0, 12.0)

#: how far below its limits the fast model aims: the same disc on another mesh scatters by this
AIM = {"temperature": 0.9995, "stress": 0.98, "hat_stress": 0.97, "tilt": 0.99}


def trade_off(folder: Path, data: pd.DataFrame, start: pd.Series, rounds: int) -> pd.DataFrame:
    """The lightest disc for each temperature limit, solved; the other limits are *start*'s.

    The fast model is least sure at the best discs, so every round solves them and learns
    from them; the last round's discs are the curve.
    """
    names = list(DIMENSIONS)
    for number in range(1, rounds + 1):
        model, found = learn(data, names), []
        for step in STEPS:
            limits = {name: start[name] for name in LIMITED}
            limits["temperature"] += step
            aims = {name: AIM[name] * limit for name, limit in limits.items()}
            best = lightest(model, names, aims)
            if best is not None:
                found.append({"limit": limits["temperature"], **best})
        curve = solve_at(folder / f"round{number}", found, names)
        curve.insert(0, "limit", [point["limit"] for point in found])
        data = pd.concat([data, curve.drop(columns="limit")], ignore_index=True)
    return curve


def safety(
    folder: Path, best: dict[str, float], limits: pd.Series, samples: int, checks: int
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """*best* under 10,000 random conditions.

    Returns the random cases, a table of the limits (how often they break, and how much lower
    they would have to be for 1 in 20) with the model's errors, and the ranking.
    """
    space = conditions()
    names = list(space.variable_names)
    box = space.to_design_space()
    solved = solve(folder / "samples", box, best, algo_name="OT_OPT_LHS", n_samples=samples, seed=3)
    unseen = solve(folder / "unseen", box, best, algo_name="OT_OPT_LHS", n_samples=checks, seed=4)
    model = learn(solved, names)
    cases = pd.DataFrame(space.compute_samples(10_000), columns=names)
    cases = pd.concat([cases, predict(model, cases)], axis=1)
    table = pd.DataFrame(
        {
            "limit": limits,
            "mean": cases[list(LIMITED)].mean(),
            "over": (cases[list(LIMITED)] > limits).mean(),
            "margin": cases[list(LIMITED)].quantile(0.95) - limits,
            "model_error": pd.Series(largest_errors(model, unseen))[list(LIMITED)],
        }
    )
    return cases, table, ranking(model, space)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--smoke", action="store_true", help="very few discs, no useful result")
    few = parser.parse_args().smoke
    logging.getLogger("gemseo").setLevel(logging.ERROR)
    results = RESULTS / "smoke" if few else RESULTS
    names, box = list(DIMENSIONS), bounds(DIMENSIONS)

    default = {name: float(Brake.model_fields[name].default) for name in names}
    start = solve_at(results / "start", [default], names).iloc[0]
    doe = {"algo_name": "OT_OPT_LHS"}
    designs = solve(results / "designs", box, **doe, n_samples=8 if few else 60, seed=1)
    unseen = solve(results / "unseen", box, **doe, n_samples=4 if few else 15, seed=2)
    model = learn(designs, names)
    errors = largest_errors(model, unseen)
    ranks = ranking(model, evenly(names))
    ranks.to_csv(results / "ranking.csv", index_label="input")

    curve = trade_off(results / "curve", designs, start, rounds=1 if few else 3)
    curve.to_csv(results / "curve.csv", index=False)
    # the curve's disc that may get as hot as the start disc
    best = curve.loc[(curve["limit"] - start["temperature"]).abs().idxmin()]
    limits = start[list(LIMITED)]
    cases, table, causes = safety(
        results / "safety", best[names].to_dict(), limits, 8 if few else 50, 4 if few else 10
    )
    cases.to_csv(results / "cases.csv", index=False)
    table.to_csv(results / "safety.csv", index_label="output")
    causes.to_csv(results / "causes.csv", index_label="input")
    summary = {
        "start": start[names + list(OUTPUTS)].to_dict(),
        "best": best[names + list(OUTPUTS)].to_dict(),
        "model_errors": errors,
        "safety": table.to_dict("index"),
    }
    (results / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    draw(results, start, curve, best, (ranks, causes), cases, table)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
