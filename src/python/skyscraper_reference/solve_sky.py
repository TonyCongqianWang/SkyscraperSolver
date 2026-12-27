import os
import sys
import argparse
from skyscraper_api.types import split_row
from skyscraper_reference.interrupts import interruptible
from skyscraper_reference.parser import parse_puzzle_input, PuzzleParseError
from skyscraper_reference.renderer import render_grid_flat, render_ascii_frame, serialize_to_string

# Persistent global registers to preserve Z3 incremental clause sharing for -s 1
_Z3_SOLVER = None
_Z3_VARS = None
_Z3_LITERALS = None
_Z3_CURRENT_N = None

END_MARKER = "--- END_OF_INSTANCE ---"

class SearchError(Exception):
    """The search ended without a proof that there are no more solutions."""

def _z3_solutions(solver, grid_vars, limit, *assumptions):
    """Yields each solution and blocks it, until the limit or unsat ends the search."""
    from z3 import sat, unsat, Or
    from skyscraper_reference.solver_core_z3 import check

    while True:
        outcome = check(solver, *assumptions)
        if outcome == unsat:
            return
        if outcome != sat:
            raise SearchError(f"Z3 gave up: {solver.reason_unknown()}")
        model = solver.model()
        sol = [[model[cell].as_long() for cell in row] for row in grid_vars]
        yield sol
        limit -= 1
        if limit == 0:
            return
        solver.add(Or([cell != value for row, values in zip(grid_vars, sol)
                       for cell, value in zip(row, values)]))

def _incremental_z3_solutions(p, limit):
    """Keeps the solver between puzzles. For few solutions."""
    global _Z3_SOLVER, _Z3_VARS, _Z3_LITERALS, _Z3_CURRENT_N
    from skyscraper_reference.solver_core_z3 import create_base_solver_with_assumptions, add_puzzle_clues_to_assumptions

    kept = _Z3_CURRENT_N == p.n
    _Z3_CURRENT_N = None  # An exception can leave the solver incomplete.
    if not kept:
        _Z3_SOLVER, _Z3_VARS, _Z3_LITERALS = create_base_solver_with_assumptions(p)
    else:
        # Add any missing value-specific constraints dynamically to the shared workspace
        add_puzzle_clues_to_assumptions(_Z3_SOLVER, _Z3_VARS, p, _Z3_LITERALS)

    # Map inputs to the exact value-specific literal flags
    assumptions = [_Z3_LITERALS[("edge", d, idx, val)] == True for d, idx, val in p.get_active_clues()]
    assumptions += [_Z3_LITERALS[("grid", r, c, val)] == True for r, c, val in p.get_active_grid_given()]

    _Z3_SOLVER.push()
    yield from _z3_solutions(_Z3_SOLVER, _Z3_VARS, limit, *assumptions)
    _Z3_SOLVER.pop()
    _Z3_CURRENT_N = p.n

def _cpsat_solutions(p, limit):
    from ortools.sat.python import cp_model
    from skyscraper_reference.solver_core_cpsat import create_base_solver, solve, SkyscraperSolutionPrinter

    solver, model, grid_vars = create_base_solver(p, randomize=True)
    solution_printer = SkyscraperSolutionPrinter(grid_vars, limit=limit)
    solver.parameters.enumerate_all_solutions = True
    outcome = solve(solver, model, solution_printer)
    if not solution_printer.limit_reached and outcome not in (cp_model.OPTIMAL, cp_model.INFEASIBLE):
        raise SearchError(f"CP-SAT gave up: {solver.StatusName(outcome)}")
    return solution_printer.solutions

def find_solutions(p, backend, limit):
    """Iterates over up to limit solutions, or all if limit is 0.

    It only ends normally if the search is complete or the limit is reached.
    Otherwise it raises SearchError, or KeyboardInterrupt after Ctrl-C.
    """
    with interruptible():
        if backend == "cpsat":
            yield from _cpsat_solutions(p, limit)
        elif 0 < limit < 20:
            yield from _incremental_z3_solutions(p, limit)
        else:
            from skyscraper_reference.solver_core_z3 import create_base_solver
            yield from _z3_solutions(*create_base_solver(p, randomize=True), limit)

def solve_and_output(p, args, puzzle_id="", f=sys.stdout):
    found = 0
    buffer = []
    prefix = f"{puzzle_id} " if puzzle_id else ""

    for sol in find_solutions(p, args.backend, args.num_solutions):
        found += 1
        if args.num_solutions == 0:
            continue
        if args.print_format == "grid":
            buffer.append(f"{prefix}{render_grid_flat(sol)}\n\n")
        elif args.print_format == "string":
            buffer.append(f"{prefix}{serialize_to_string(p, sol)}\n\n")
        elif args.print_format == "all":
            buffer.append(f"--- Solution #{found} {prefix}---\n\n{render_ascii_frame(p.n, sol, p.clues)}\n{serialize_to_string(p, sol)}\n\n")

    if found == 0:
        buffer.append(f"{prefix}UNSATISFIABLE (No Solution Found)")

    if found > 0 and (args.print_format == "all" or args.num_solutions == 0):
        print(f"Total Unique Solutions Found: {found}\n", file=f)

    for solution in buffer:
        print(solution, file=f)

    print(END_MARKER, file=f, flush=True)

def solve_stdin(args, f):
    """Solves one puzzle per line. Returns 1 if any of them failed."""
    failed = 0
    instance = 0
    for line_no, line in enumerate(sys.stdin, 1):
        line = line.strip()
        if not line: continue
        instance += 1
        print(f"--- INSTANCE {instance} ---", file=f, flush=True)
        try:
            p = parse_puzzle_input(split_row(line))
            solve_and_output(p, args, puzzle_id=f"[Line {line_no}]", f=f)
        except OSError:  # of a write; see write_safely
            raise
        except Exception as e:
            failed = 1
            print(f"Error ({instance}): line {line_no}: {e}", file=sys.stderr)
            print(END_MARKER, file=f, flush=True)
    return failed

def run(args, f):
    try:
        if args.stdin:
            return solve_stdin(args, f)
        solve_and_output(parse_puzzle_input(args.input), args, f=f)
    except (PuzzleParseError, SearchError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrupted: the search is not complete.", file=sys.stderr)
        return 130
    return 0

def write_safely(args, f, auto_selected=False):
    """run(), with one line for a failed write; a closed pipe (| head) is silent."""
    try:
        if auto_selected:
            try:
                print(f"Auto-selected backend: {args.backend}", flush=True)
            except OSError:
                if f is sys.stdout:
                    raise
                # The solutions go to a file, so go on without this line.
                os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        status = run(args, f)
        if f is not None:  # stdout is closed
            f.flush()
        return status
    except OSError as e:
        if not isinstance(e, BrokenPipeError):
            print(f"Error: {e}", file=sys.stderr)
        # Python would fail again when it writes the rest at the end.
        for output in {f, sys.stdout} - {None}:
            os.dup2(os.open(os.devnull, os.O_WRONLY), output.fileno())
        return 1

def main():
    parser = argparse.ArgumentParser(description="Skyscraper Puzzle Solver Engine.")
    parser.add_argument("input", type=str, nargs="*", help="Input properties (optional if --stdin is used).")
    parser.add_argument("-b", "--backend", type=str, choices=["z3", "cpsat"], default=None, help="Solver backend to use.")
    parser.add_argument("-s", "--num_solutions", type=int, default=1, help="Max solutions to track.")
    parser.add_argument("-p", "--print_format", type=str, choices=["grid", "string", "all"], default="all")
    parser.add_argument("-o", "--output", type=str, default=None, help="Output destination file path.")
    parser.add_argument("--stdin", action="store_true", help="Read puzzles sequentially from stdin.")
    args = parser.parse_args()
    if args.num_solutions < 0:
        parser.error("-s must not be negative")

    auto_selected = args.backend is None
    if auto_selected:
        args.backend = "z3" if args.num_solutions == 1 else "cpsat"

    if not args.stdin and not args.input:
        parser.print_help()
        sys.exit(1)

    if args.output:
        try:
            f = open(args.output, "w", encoding="utf-8")
        except OSError as e:
            sys.exit(f"Error: {e}")
        with f:
            sys.exit(write_safely(args, f, auto_selected))
    sys.exit(write_safely(args, sys.stdout, auto_selected))

if __name__ == "__main__":
    main()
