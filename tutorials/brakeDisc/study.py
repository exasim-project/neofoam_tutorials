"""What GEMSEO does with the brake disc: sample it, learn it, rank, optimise, vary."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from brake import Brake, Response, discipline
from gemseo import create_scenario, create_surrogate, sample_disciplines
from gemseo.algos.parameter_space import ParameterSpace
from gemseo.core.discipline import Discipline
from gemseo.datasets.io_dataset import IODataset
from gemseo.uncertainty.sensitivity.sobol_analysis import SobolAnalysis
from gemseo_neofoam import design_space

OUTPUTS = tuple(Response.model_fields)
#: what a better disc must not raise
LIMITED = ("temperature", "stress", "hat_stress", "tilt")
#: how far each condition may be off, either way
SPREAD = {
    "cooling": 18.0,  # 30 %
    "heat": 0.15,
    "conductivity": 5.0,  # 10 %
    "stiffness": 11.0,  # 10 %
    "expansion": 0.55,  # 5 %
    "ring_error": 0.2,  # [mm]
}


def solve(
    folder: Path, space: Any, at: Mapping[str, float] | None = None, **doe: Any
) -> pd.DataFrame:
    """Solve a disc for each point of the GEMSEO DOE *doe*; a row each, inputs and outputs.

    *at* sets the inputs outside *space*. The rows stay in ``folder/samples.csv`` and are
    read from there the next time; remove the folder to solve again.
    """
    table = folder / "samples.csv"
    if not table.exists():
        disc = discipline(folder / "runs")
        fixed = {name: np.array([value]) for name, value in (at or {}).items()}
        disc.default_input_data = {**disc.default_input_data, **fixed}
        names = list(OUTPUTS)
        solved = sample_disciplines([disc], space, names, n_processes=4, **doe)
        rows(solved).to_csv(table, index=False)
    return pd.read_csv(table)


def solve_at(folder: Path, points: Sequence[Mapping[str, float]], names: Sequence[str]) -> Any:
    """Solve the discs *points*, given by their inputs *names*."""
    samples = np.array([[point[name] for name in names] for point in points])
    return solve(folder, bounds(names), algo_name="CustomDOE", samples=samples)


def rows(data: IODataset) -> pd.DataFrame:
    """*data* with one plain column per variable."""
    return pd.DataFrame(data.to_numpy(), columns=data.columns.get_level_values("VARIABLE"))


def bounds(names: Sequence[str]) -> Any:
    """The design space of the inputs *names*; the disc keeps its defaults for the others."""
    return design_space(Brake).filter(list(names))


def learn(data: pd.DataFrame, names: Sequence[str]) -> Discipline:
    """A Gaussian process from the inputs *names* to every output, trained on *data*."""
    training = IODataset()
    training.add_input_group(data[list(names)].to_numpy(), list(names))
    training.add_output_group(data[list(OUTPUTS)].to_numpy(), list(OUTPUTS))
    return create_surrogate("GaussianProcessRegressor", training)


def predict(model: Discipline, points: pd.DataFrame) -> pd.DataFrame:
    """The outputs of *model* at every row of *points*."""
    names = list(model.io.input_grammar)
    values = {name: points[name].to_numpy()[:, None] for name in names}
    predicted = model.regression_model.predict(values)
    return pd.DataFrame({name: predicted[name][:, 0] for name in OUTPUTS})


def largest_errors(model: Discipline, unseen: pd.DataFrame) -> dict[str, float]:
    """The largest relative error of *model* on the solved discs *unseen*, for each output."""
    errors = (predict(model, unseen) / unseen[list(OUTPUTS)] - 1).abs().max()
    return {name: float(value) for name, value in errors.items()}


def evenly(names: Sequence[str]) -> ParameterSpace:
    """Every input of *names* anywhere between its bounds, for a ranking."""
    space, between = ParameterSpace(), bounds(names)
    for name in names:
        lower, upper = (
            float(b(name)[0]) for b in (between.get_lower_bound, between.get_upper_bound)
        )
        space.add_random_variable(name, "OTUniformDistribution", minimum=lower, maximum=upper)
    return space


def conditions() -> ParameterSpace:
    """What is not known exactly: most likely as assumed, at most SPREAD off; any wear."""
    space = ParameterSpace()
    for name, spread in SPREAD.items():
        middle = Brake.model_fields[name].default
        space.add_random_variable(
            name,
            "OTTriangularDistribution",
            minimum=middle - spread,
            mode=middle,
            maximum=middle + spread,
        )
    space.add_random_variable("wear", "OTUniformDistribution", minimum=0.0, maximum=1.0)
    return space


def ranking(model: Discipline, space: ParameterSpace, samples: int = 10_000) -> pd.DataFrame:
    """The total Sobol index of every input (row) for every output (column).

    The share of an output's variance that would go if this input were known.
    """
    analysis = SobolAnalysis()
    analysis.compute_samples([model], space, samples, compute_second_order=False)
    total = analysis.compute_indices().total
    return pd.DataFrame(
        {name: {key: float(v[0]) for key, v in total[name][0].items()} for name in OUTPUTS}
    )


def lightest(model: Discipline, names: Sequence[str], limits: Mapping[str, float]) -> dict | None:
    """The lightest disc of *model* within *limits*; None if it finds none."""
    scenario = create_scenario([model], "mass", bounds(names), formulation_name="DisciplinaryOpt")
    for name, limit in limits.items():
        scenario.add_constraint(name, constraint_type="ineq", value=limit)
    scenario.set_differentiation_method("finite_differences", 1e-5)
    scenario.execute(
        algo_name="MultiStart",
        max_iter=1500,
        n_start=10,
        opt_algo_name="SLSQP",
        normalize_design_space=True,
        doe_algo_settings={"seed": 1},
    )
    best = scenario.optimization_result
    if not best.is_feasible:
        return None
    return {name: float(v[0]) for name, v in best.x_opt_as_dict.items()}
