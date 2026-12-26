"""The Z3 and CP-SAT reference solvers as skyscraper_api backends.

Registered as "z3" and "cpsat". Each solve builds a fresh, unrandomized
model from solver_core_z3 or solver_core_cpsat and enumerates solutions by
blocking (Z3) or with a solution callback (CP-SAT), as solve_sky does. Ctrl-C
during a search raises KeyboardInterrupt, as in any other Python code. The
models are unchanged and independent of the native solver.
"""

from skyscraper_api import BackendUnavailableError, SolveOptions, SolveResult, Status

from .interrupts import interruptible
from .models import Puzzle as ModelPuzzle

_INSTALL_HINT = "install the reference extra: pip install -e '.[reference]'"


def _model_puzzle(puzzle):
    n, clues = puzzle.size, puzzle.clues
    sides = {side: list(clues[k * n:(k + 1) * n]) for k, side in enumerate("NSWE")}
    grid = [list(puzzle.givens[r * n:(r + 1) * n]) for r in range(n)]
    return ModelPuzzle(n, sides, grid)


def _flat(rows):
    return tuple(value for row in rows for value in row)


class _Domains:
    """The values each cell has in the solutions added; get() is None when
    the options do not ask for them."""

    def __init__(self, puzzle, options):
        self._cells = [set() for _ in puzzle.givens] if options.keeps_domains else None

    def add(self, solution):
        if self._cells is not None:
            for values, value in zip(self._cells, solution):
                values.add(value)

    def get(self):
        return None if self._cells is None else tuple(tuple(sorted(c)) for c in self._cells)


class Z3Backend:
    """Exhaustive Z3 enumeration with blocking clauses."""

    name = "z3"

    def __init__(self):
        try:
            with interruptible():
                import z3
                from . import solver_core_z3
        except ImportError as error:
            raise BackendUnavailableError(f"z3 is not installed ({error}); {_INSTALL_HINT}") from error
        self._z3, self._core = z3, solver_core_z3

    def solve(self, puzzle, options=SolveOptions()):
        with interruptible():
            return self._solve(puzzle, options)

    def _solve(self, puzzle, options):
        z3, limit = self._z3, options.max_solutions
        model_puzzle = _model_puzzle(puzzle)
        solver, cells = self._core.create_base_solver(model_puzzle, randomize=False)
        count, solutions, domains = 0, [], _Domains(puzzle, options)
        while True:
            outcome = self._core.check(solver)
            if outcome == z3.unsat:
                return SolveResult(Status.COMPLETE, count, solutions, self.name,
                                   domains=domains.get())
            if outcome != z3.sat:
                return SolveResult(Status.ERROR, count, solutions, self.name,
                                   {"reason": str(solver.reason_unknown())}, domains.get())
            model = solver.model()
            grid = [[model[cell].as_long() for cell in row] for row in cells]
            count += 1
            flat = _flat(grid)
            domains.add(flat)
            if options.keeps_solutions:
                solutions.append(flat)
            elif options.keeps_last_solution:
                solutions = [flat]
            if limit and count >= limit:
                return SolveResult(Status.LIMIT, count, solutions, self.name)
            solver.add(z3.Or([cell != value for row, values in zip(cells, grid)
                              for cell, value in zip(row, values)]))


class CpSatBackend:
    """OR-Tools CP-SAT enumeration with a solution callback."""

    name = "cpsat"

    def __init__(self):
        try:
            with interruptible():
                from ortools.sat.python import cp_model
                from . import solver_core_cpsat
        except ImportError as error:
            raise BackendUnavailableError(
                f"OR-Tools is not installed ({error}); {_INSTALL_HINT}") from error
        self._cp_model, self._core = cp_model, solver_core_cpsat

    def solve(self, puzzle, options=SolveOptions()):
        with interruptible():
            return self._solve(puzzle, options)

    def _solve(self, puzzle, options):
        cp_model, limit = self._cp_model, options.max_solutions
        solver, model, cells = self._core.create_base_solver(_model_puzzle(puzzle),
                                                             randomize=False)
        domains = _Domains(puzzle, options)

        class Collector(cp_model.CpSolverSolutionCallback):
            def __init__(self):
                super().__init__()
                self.count, self.solutions = 0, []
                self.limit_reached = False

            def on_solution_callback(self):
                self.count += 1
                if options.return_solutions or options.keeps_domains:
                    flat = _flat([[self.Value(c) for c in row] for row in cells])
                    domains.add(flat)
                    if options.keeps_solutions:
                        self.solutions.append(flat)
                    elif options.keeps_last_solution:
                        self.solutions = [flat]
                if limit and self.count >= limit:
                    self.limit_reached = True
                    self.StopSearch()

        collector = Collector()
        solver.parameters.enumerate_all_solutions = True
        outcome = self._core.solve(solver, model, collector)
        if collector.limit_reached:
            status = Status.LIMIT
        elif outcome in (cp_model.OPTIMAL, cp_model.INFEASIBLE):
            status = Status.COMPLETE
        else:
            status = Status.ERROR
        details = {} if status is not Status.ERROR else {"reason": solver.StatusName(outcome)}
        return SolveResult(status, collector.count, collector.solutions, self.name, details,
                           domains.get())
