"""``operatorBenchmark``: time and error of finite-volume operators, OpenFOAM against NeoN.

T = sin(pi x) sin(pi y) sin(pi z) and V = T (1 2 3) on the case's mesh of the unit box are
transported by U = (1 1 1) and diffused by Gamma = 1. Every time step evaluates each operator of
``OPERATORS`` explicitly and assembles it implicitly, one framework operation each; its
OpenTelemetry span ``<operator>.<form>`` in ``telemetry/`` is the call without the framework.
``errors.csv`` gets the errors against the analytical solution (implicit: of A T - b).
``executor`` in ``system/controlDict`` selects ``pybFoam`` (OpenFOAM's operators) or a NeoN
executor (``Serial``, ``CPU``, ``GPU``).

Under ``mpirun ... -parallel`` every span starts and ends with all ranks (a barrier), and
``errors.csv`` holds the errors over all ranks. ``writeValues true`` in ``system/controlDict``
writes each rank's operator values and global cell ids to ``values/rank<N>.npz``; ``threads``
are a rank's Kokkos host threads (the CPU executor's), 0 all hardware threads.
"""

import csv
import ctypes
import sys
from pathlib import Path
from typing import Annotated, Any, Callable, NamedTuple, Optional

import numpy as np
import pybFoam as pyf
from foamlib import FoamFile
from neofoam import Depends, Solver, field, telemetry
from neofoam import neofoam_bindings as nfb
from neofoam.foam.initialization import create_time_mesh
from neofoam.framework.context import Context
from neofoam.framework.graph import DAGResolver
from neofoam.framework.initialization import (
    ConfigContext,
    InitializerBuilder,
    InitStep,
    LoadResult,
    StagedInitRunner,
    StagedInitSpec,
    lazy,
)
from neofoam.framework.operations import IterativeOp, Operation, Operations, StepBuilder
from neofoam.framework.types import OperationMetadata
from neofoam.solver.neon_runtime import ensure_neon_initialized, requested_executor
from pybFoam import fvc, fvm


class Operator(NamedTuple):
    """The sum of *terms* applied to *field*, a laplacian after the first term subtracted."""

    terms: tuple[str, ...]
    field: str = "T"
    forms: tuple[str, ...] = ("explicit", "implicit")

    def combine(self, term: Callable[[str], Any]) -> Any:
        total = term(self.terms[0])
        for name in self.terms[1:]:
            total = total - term(name) if name == "laplacian" else total + term(name)
        return total


#: What is measured: a new entry is timed, checked and written to errors.csv.
OPERATORS = {
    "div": Operator(("div",)),
    "laplacian": Operator(("laplacian",)),
    "divLaplacian": Operator(("div", "laplacian")),
    "ddtDivLaplacian": Operator(("ddt", "div", "laplacian"), forms=("implicit",)),
    "grad": Operator(("grad",), forms=("explicit",)),
    "divV": Operator(("div",), "V"),
    "laplacianV": Operator(("laplacian",), "V"),
    "divLaplacianV": Operator(("div", "laplacian"), "V"),
    "gradV": Operator(("grad",), "V", forms=("explicit",)),
}
#: V = T * DIRECTION
DIRECTION = np.array([1.0, 2.0, 3.0])


class OpenFOAMOperators:
    """OpenFOAM's fvc and fvm operators through pybFoam."""

    def __init__(self, mesh: Any, t: Any) -> None:
        self.fields: dict[str, Any] = {
            "T": pyf.volScalarField.read_field(mesh, "T"),
            "V": pyf.volVectorField.read_field(mesh, "V"),
        }
        for name, values in (("T", t), ("V", np.outer(t, DIRECTION))):
            np.asarray(self.fields[name].internalField())[:] = values
            self.fields[name].correctBoundaryConditions()
        self.coefficients = {
            "div": (pyf.createPhi(pyf.volVectorField.read_field(mesh, "U")),),
            "laplacian": (fvc.interpolate(pyf.volScalarField.read_field(mesh, "Gamma")),),
        }

    def _build(self, module: Any, operator: Operator) -> Any:
        psi = self.fields[operator.field]
        return operator.combine(
            lambda term: getattr(module, term)(*self.coefficients.get(term, ()), psi)
        )

    def explicit(self, operator: Operator) -> Any:
        return self._build(fvc, operator)

    def implicit(self, operator: Operator) -> Any:
        return self._build(fvm, operator)

    def values(self, operator: Operator, form: str) -> Any:
        """The cell values of the explicit operator or of A T - b."""
        if form == "explicit":
            return np.array(self.explicit(operator).ref().internalField())
        psi = self.fields[operator.field]
        values = np.asarray(psi.internalField())
        if "ddt" in operator.terms:
            np.asarray(psi.oldTime().internalField())[:] = values / 2
        matrix_type = pyf.fvScalarMatrix if operator.field == "T" else pyf.fvVectorMatrix
        matrix = matrix_type(self.implicit(operator))
        diagonal, rest = (np.array(x.ref().internalField()) for x in (matrix.A(), matrix.H()))
        return (diagonal * values.T).T - rest


class NeoNOperators:
    """NeoN's exp and imp operators; every call returns when the (GPU) kernels are done."""

    def __init__(self, foam_time: Any, executor: str, t: Any) -> None:
        threads = FoamFile("system/controlDict").get("threads", 0)
        if threads:
            # Kokkos starts as many threads as OpenMP: nn.initialize drops --kokkos-num-threads,
            # and OMP_NUM_THREADS is read before a row's value could be set
            ctypes.CDLL("libgomp.so.1").omp_set_num_threads(threads)
        ensure_neon_initialized(["operatorBenchmark"])
        import neon._neon as nn

        self.rt = nfb.create_adapter_run_time(foam_time, executor)
        self.rt.fv_schemes_dict = nfb.map_fv_schemes(self.rt.fv_schemes_dict)
        self.fields = {
            "T": nfb.read_scalar_volume_field(self.rt, "T"),
            "V": nfb.read_vector_volume_field(self.rt, "V"),
        }
        nfb.copy_from_host(self.fields["T"], t)
        self.fields["V"][:] = nn.Vec3(*DIRECTION)
        self.fields["V"] *= self.fields["T"]
        self.fields["V"].correct_boundary_conditions()
        nfb.copy_from_host(nn.old_time(self.fields["T"]), t / 2)
        phi = nfb.create_phi(self.rt, "U")
        gamma = nfb.create_uniform_surface_field(self.rt, "Gamma", 1.0)
        self.exp = {
            "T": {"div": lambda psi: nn.exp.div(phi, psi)},
            "V": {"div": lambda psi: nfb.exp_div(phi, psi)},
        }
        for terms in self.exp.values():
            terms["laplacian"] = lambda psi: nn.exp.laplacian(gamma, psi)
        self.imp = {
            "ddt": nn.imp.ddt,
            "div": lambda psi: nn.imp.div(phi, psi),
            "laplacian": lambda psi: nn.imp.laplacian(gamma, psi),
        }
        self.expressions = {"T": nn.ExpressionScalar, "V": nn.ExpressionVector}
        self.equations = {"T": nfb.PDESolverScalar, "V": nfb.PDESolverVec3}
        self.flag = nn.ScalarVector(self.rt.executor, 1, 0.0)

    def _expression(self, terms: dict[str, Any], operator: Operator) -> Any:
        psi = self.fields[operator.field]
        empty = self.expressions[operator.field](self.rt.executor)
        return empty + operator.combine(lambda term: terms[term](psi))

    def explicit(self, operator: Operator) -> Any:
        name = operator.field
        if operator.terms == ("grad",):
            result = nfb.exp.grad(self.fields[name], self.rt.fv_schemes_dict).internal_vector()
        else:
            expression = self._expression(self.exp[name], operator)
            result = nfb.evaluate(expression, self.rt.nf_mesh, self.rt.fv_schemes_dict)
        self.flag.copy_to_host()  # a copy to the host waits for the kernels
        return result

    def implicit(self, operator: Operator) -> Any:
        # the matrix is reused between calls, as in NeoFOAM's solvers
        psi = self.fields[operator.field]
        expression = self._expression(self.imp, operator)
        equation = self.equations[operator.field](expression, psi, self.rt)
        equation.assemble()
        self.flag.copy_to_host()
        return equation

    def values(self, operator: Operator, form: str) -> Any:
        """The cell values of the explicit operator or of A T - b, of the assembled matrix."""
        if form == "explicit":
            values = np.asarray(self.explicit(operator).copy_to_host()).copy()
            if values.shape[-1] == 9:  # NeoN's grad(V) is the transpose of OpenFOAM's
                values = values.reshape(-1, 3, 3).transpose(0, 2, 1).reshape(-1, 9)
            return values
        psi = self.fields[operator.field]
        # the field, not its internal vector: its processor faces couple the ranks
        result = nfb.residual(self.implicit(operator).linear_system(), psi)
        volumes = np.asarray(self.rt.nf_mesh.cell_volumes.copy_to_host())
        return (np.asarray(result.copy_to_host()).T / volumes).T


class ErrorPart(NamedTuple):
    """The error of one rank's cells: their number, sum of squares and maximum."""

    cells: int
    squares: float
    maximum: float


def reduce_errors(parts: list[ErrorPart]) -> tuple[int, float, float]:
    """The cells, L2 and max error over all ranks (the box's cells are all the same size)."""
    cells = sum(part.cells for part in parts)
    l2 = np.sqrt(sum(part.squares for part in parts) / cells)
    return cells, float(l2), max(part.maximum for part in parts)


def barrier() -> None:
    """Wait for every rank: pybFoam binds no MPI barrier, an allreduce waits as well."""
    if pyf.Pstream.parRun():
        pyf.gMax(pyf.scalarField([0.0]))


def gathered(value: float) -> list[float]:
    """*value* of every rank, in rank order: an allreduce per rank, pybFoam binds no gather."""
    rank = pyf.Pstream.myProcNo()
    return [
        pyf.gMax(pyf.scalarField([value if other == rank else -pyf.GREAT]))
        for other in range(pyf.Pstream.nProcs())
    ]


def global_cells(cells: int) -> Any:
    """The global id of each of this rank's cells: decomposePar's ``cellProcAddressing``."""
    if not pyf.Pstream.parRun():
        return np.arange(cells)
    path = Path(f"processor{pyf.Pstream.myProcNo()}/constant/polyMesh/cellProcAddressing")
    return np.asarray(FoamFile(path)[None])


def analytical(centres: Any) -> dict[str, Any]:
    """T and its div(U T), laplacian, grad and ddt (from T/2 a time step of 1 ago)."""
    s, c = np.sin(np.pi * centres).T, np.cos(np.pi * centres).T
    t = s.prod(axis=0)
    grad = np.pi * np.array([c[0] * s[1] * s[2], s[0] * c[1] * s[2], s[0] * s[1] * c[2]]).T
    laplacian = -3 * np.pi**2 * t
    return {"T": t, "ddt": t / 2, "div": grad.sum(axis=1), "laplacian": laplacian, "grad": grad}


def create_exact(ctx: dict[str, Any]) -> dict[str, Any]:
    return analytical(np.array(ctx["mesh"].C().internalField()))


def create_operators(ctx: dict[str, Any]) -> Any:
    t = ctx["fields.exact"]["T"]
    if requested_executor() == "pybFoam":
        return OpenFOAMOperators(ctx["mesh"], t)
    return NeoNOperators(ctx["runtime"], requested_executor(), t)


def create_init() -> StagedInitRunner:
    spec = StagedInitSpec.build("operatorBenchmark")

    @spec.load  # type: ignore[untyped-decorator]
    def load_config() -> LoadResult:
        return LoadResult(core_models=[], optional_models=[])

    @spec.resolve  # type: ignore[untyped-decorator]
    def resolve_models(config: ConfigContext) -> None:
        pass

    @spec.build  # type: ignore[untyped-decorator]
    def build_fields(core_models: list[Any], optional_models: list[Any]) -> list[InitStep]:
        builder = InitializerBuilder()
        builder.extend(create_time_mesh(runner.argv))
        builder.add(lazy("time", lambda ctx: ctx["runtime"], depends_on=["runtime"]))
        builder.add(field("exact", create_exact, depends_on=["mesh"]))
        builder.add(field("operators", create_operators, depends_on=["runtime", "fields.exact"]))
        return list(builder.build())

    runner = StagedInitRunner(spec.finalize())
    return runner


operatorBenchmark = Solver("operatorBenchmark")


@operatorBenchmark.initializer  # type: ignore[untyped-decorator]
def initialize(self: Any, init: Annotated[StagedInitRunner, Depends(create_init)]) -> Context:
    return init.run()


def add_operation(name: str, form: str) -> None:
    """Register the operation ``<name>_<form>``, which calls the operator in a span."""

    @operatorBenchmark.operation(name=f"{name}_{form}")  # type: ignore[untyped-decorator]
    def call(self: Any, operators: Any) -> None:
        # the barriers time every rank from the same start to the end of the slowest one
        barrier()
        with telemetry.span(f"{name}.{form}"):
            getattr(operators, form)(OPERATORS[name])
            barrier()


for _name, _operator in OPERATORS.items():
    for _form in _operator.forms:
        add_operation(_name, _form)


def error_over_ranks(values: Any, expected: Any) -> tuple[int, float, float]:
    """The cells, L2 and max error of *values* against *expected*, over all ranks."""
    error = np.linalg.norm(values - expected, axis=1)
    part = (len(error), float(np.sum(error**2)), float(error.max()))
    ranks = zip(*(gathered(quantity) for quantity in part), strict=True)
    return reduce_errors([ErrorPart(int(cells), squares, top) for cells, squares, top in ranks])


@operatorBenchmark.operation()  # type: ignore[untyped-decorator]
def write_errors(self: Any, operators: Any, exact: Any) -> None:
    rows, values = [], {}
    for name, operator in OPERATORS.items():
        expected = operator.combine(exact.__getitem__)
        expected = expected.reshape(len(expected), -1)
        if operator.field == "V":
            expected = (expected[:, :, None] * DIRECTION).reshape(len(expected), -1)
        for form in operator.forms:
            values[f"{name}.{form}"] = operators.values(operator, form).reshape(expected.shape)
            rows.append([name, form, *error_over_ranks(values[f"{name}.{form}"], expected)])
    Path("values").mkdir(exist_ok=True)
    if FoamFile("system/controlDict").get("writeValues", False):
        cells = global_cells(len(exact["T"]))
        np.savez(f"values/rank{pyf.Pstream.myProcNo()}.npz", cells=cells, **values)
    if not pyf.Pstream.master():
        return
    with Path("errors.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["operator", "form", "cells", "l2_error", "max_error"])
        writer.writerows(rows)


@operatorBenchmark.execution_graph_step  # type: ignore[untyped-decorator]
def execution_graph(self: Any, domain_name: Optional[str] = None) -> tuple[StepBuilder, Operations]:
    builder = StepBuilder()
    time_loop = Operation(
        func=IterativeOp(lambda ctx: bool(ctx.time.loop())),
        metadata=OperationMetadata(op_name="time_loop"),
    )
    with builder.loop(time_loop) as step:
        for name, operator in OPERATORS.items():
            for form in operator.forms:
                step.step(self.operations[f"{name}_{form}"])
    builder.step(self.operations["write_errors"])
    return builder, Operations()


def run(argv: list[str]) -> None:
    """Run the benchmark on the case in the working directory."""
    telemetry.configure(case_dir=Path.cwd())
    solver = operatorBenchmark.instantiate(argv=["operatorBenchmark", *argv[1:]])
    ctx = solver.initialize()
    DAGResolver().resolve(*solver.execution_graph()).operations.run(ctx)
    telemetry.shutdown()


if __name__ == "__main__":
    run(sys.argv)
