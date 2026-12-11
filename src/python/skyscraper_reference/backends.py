"""The Z3 and CP-SAT reference solvers as skyscraper_api backends.

Registered as "z3" and "cpsat". Each solve builds a fresh, unrandomized
model from solver_core_z3 or solver_core_cpsat and enumerates solutions by
blocking (Z3) or with a solution callback (CP-SAT), as solve_sky does. The
models are unchanged and independent of the native solver.
"""

from skyscraper_api import BackendUnavailableError, SolveOptions, SolveResult, Status

from .models import Puzzle as ModelPuzzle

_INSTALL_HINT = "install the reference extra: pip install -e '.[reference]'"


def _model_puzzle(puzzle):
    n, clues = puzzle.size, puzzle.clues
    sides = {side: list(clues[k * n:(k + 1) * n]) for k, side in enumerate("NSWE")}
    grid = [list(puzzle.givens[r * n:(r + 1) * n]) for r in range(n)]
    return ModelPuzzle(n, sides, grid)


def _flat(rows):
    return tuple(value for row in rows for value in row)


class Z3Backend:
    """Exhaustive Z3 enumeration with blocking clauses."""

    name = "z3"

    def __init__(self):
        try:
            import z3
            from . import solver_core_z3
        except ImportError as error:
            raise BackendUnavailableError(f"z3 is not installed ({error}); {_INSTALL_HINT}") from error
        self._z3, self._core = z3, solver_core_z3

    def solve(self, puzzle, options=SolveOptions()):
        z3, limit = self._z3, options.max_solutions
        model_puzzle = _model_puzzle(puzzle)
        solver, cells = self._core.create_base_solver(model_puzzle, randomize=False)
        count, solutions = 0, []
        while True:
            outcome = solver.check()
            if outcome == z3.unsat:
                return SolveResult(Status.COMPLETE, count, solutions, self.name)
            if outcome != z3.sat:
                return SolveResult(Status.ERROR, count, solutions, self.name,
                                   {"reason": str(solver.reason_unknown())})
            model = solver.model()
            grid = [[model[cell].as_long() for cell in row] for row in cells]
            count += 1
            if options.keeps_solutions:
                solutions.append(_flat(grid))
            if limit and count >= limit:
                return SolveResult(Status.LIMIT, count, solutions, self.name)
            solver.add(z3.Or([cell != value for row, values in zip(cells, grid)
                              for cell, value in zip(row, values)]))


class CpSatBackend:
    """OR-Tools CP-SAT enumeration with a solution callback."""

    name = "cpsat"

    def __init__(self):
        try:
            from ortools.sat.python import cp_model
            from . import solver_core_cpsat
        except ImportError as error:
            raise BackendUnavailableError(
                f"OR-Tools is not installed ({error}); {_INSTALL_HINT}") from error
        self._cp_model, self._core = cp_model, solver_core_cpsat

    def solve(self, puzzle, options=SolveOptions()):
        cp_model, limit = self._cp_model, options.max_solutions
        solver, model, cells = self._core.create_base_solver(_model_puzzle(puzzle),
                                                             randomize=False)
        keep = options.keeps_solutions

        class Collector(cp_model.CpSolverSolutionCallback):
            def __init__(self):
                super().__init__()
                self.count, self.solutions = 0, []

            def on_solution_callback(self):
                self.count += 1
                if keep:
                    self.solutions.append(_flat([[self.Value(c) for c in row] for row in cells]))
                if limit and self.count >= limit:
                    self.StopSearch()

        collector = Collector()
        solver.parameters.enumerate_all_solutions = True
        outcome = solver.Solve(model, collector)
        if limit and collector.count >= limit:
            status = Status.LIMIT
        elif outcome in (cp_model.OPTIMAL, cp_model.INFEASIBLE):
            status = Status.COMPLETE
        else:
            status = Status.ERROR
        details = {} if status is not Status.ERROR else {"reason": solver.StatusName(outcome)}
        return SolveResult(status, collector.count, collector.solutions, self.name, details)
