"""Puzzle, options, result and status types shared by every backend."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from operator import index
import re


class PuzzleFormatError(ValueError):
    """A puzzle is malformed: wrong lengths, non-integers or values out of range."""


class Status(str, Enum):
    """How a solve ended. The value is a stable lower-case name."""

    COMPLETE = "complete"    # search exhausted: solution_count is exact
    LIMIT = "limit"          # max_solutions reached; more may exist
    TIMEOUT = "timeout"      # a backend budget expired; the count is partial
    CANCELLED = "cancelled"  # stopped on request; the count is partial
    INVALID = "invalid"      # the backend rejected the instance before search
    ERROR = "error"          # the backend failed; the count is unreliable


def _integers(values, name):
    if isinstance(values, (str, bytes)):
        raise PuzzleFormatError(f"{name} must be a sequence of integers, not text")
    try:
        items = tuple(values)
    except TypeError:
        raise PuzzleFormatError(f"{name} must be a sequence of integers") from None
    result = []
    for value in items:
        if isinstance(value, bool):
            raise PuzzleFormatError(f"{name} must contain integers, not bools")
        try:
            result.append(index(value))
        except TypeError:
            raise PuzzleFormatError(f"{name} must contain integers") from None
    return tuple(result)


def _parse_integers(text, name):
    try:
        return tuple(int(token) for token in text.split())
    except ValueError:
        raise PuzzleFormatError(f"{name} must be whitespace-separated integers") from None


_ROW = re.compile(r"""("[^"]*"|'[^']*')(?:[^\S\r\n]+("[^"]*"|'[^']*'))?""")


def split_row(line):
    """The clue text and, if there is one, the given text of a benchmark row.

    Both must be in quotes. Without them, 16 clues and 16 givens of size 4 would
    look like the 32 clues of size 8.
    """
    match = _ROW.fullmatch(line.strip())
    if not match:
        raise PuzzleFormatError("Expected the clues and optional givens, each in quotes, "
                                "with a space between them")
    return [text[1:-1] for text in match.groups() if text]


@dataclass(frozen=True)
class Puzzle:
    """A square Skyscraper instance.

    clues has 4 * size entries in CLI order: top, bottom, left, right. The
    top and bottom clues are listed from column 0, the left and right clues
    from row 0. givens has size ** 2 entries in row-major order. Zero means
    missing in both. The size is not capped here: a backend may support
    fewer sizes (the native solver supports 1 to 9).
    """

    clues: tuple
    givens: tuple = None
    size: int = field(init=False)

    def __post_init__(self):
        clues = _integers(self.clues, "clues")
        if not clues or len(clues) % 4:
            raise PuzzleFormatError(
                f"clues must have a positive multiple of 4 entries, got {len(clues)}")
        size = len(clues) // 4
        if self.givens is None:
            givens = (0,) * (size * size)
        else:
            givens = _integers(self.givens, "givens")
            if len(givens) != size * size:
                raise PuzzleFormatError(
                    f"givens must have {size * size} entries for size {size}, got {len(givens)}")
        for name, values in (("clues", clues), ("givens", givens)):
            if any(not 0 <= value <= size for value in values):
                raise PuzzleFormatError(f"{name} must be between 0 and {size}")
        object.__setattr__(self, "clues", clues)
        object.__setattr__(self, "givens", givens)
        object.__setattr__(self, "size", size)

    @classmethod
    def parse(cls, clues, givens=""):
        """Build a puzzle from whitespace-separated clue and given text."""
        clue_values = _parse_integers(clues, "clues")
        given_values = _parse_integers(givens, "givens") if givens.strip() else None
        return cls(clue_values, given_values)

    @classmethod
    def from_line(cls, line):
        """Parse a benchmark row: the clues and optional givens, each in quotes."""
        return cls.parse(*split_row(line))

    def clue_text(self):
        return " ".join(map(str, self.clues))

    def givens_text(self):
        return " ".join(map(str, self.givens))

    def to_line(self):
        """Format as a benchmark row that from_line reads back."""
        clues = f'"{self.clue_text()}"'
        return f'{clues} "{self.givens_text()}"' if any(self.givens) else clues


@dataclass(frozen=True)
class SolveOptions:
    """Options every backend honours.

    max_solutions stops the search after that many solutions; zero counts
    every solution. When return_solutions is true, a positive max_solutions
    also returns the solutions found, up to that many, and exhaustive counting
    (zero) only the last one found. Exhaustive counting also returns the
    domains of all solutions (SolveResult.domains), whatever return_solutions
    is.
    """

    max_solutions: int = 1
    return_solutions: bool = True

    def __post_init__(self):
        if isinstance(self.max_solutions, bool):
            raise TypeError("max_solutions must be an integer")
        limit = index(self.max_solutions)
        if limit < 0:
            raise ValueError("max_solutions must be non-negative")
        object.__setattr__(self, "max_solutions", limit)
        object.__setattr__(self, "return_solutions", bool(self.return_solutions))

    @property
    def keeps_solutions(self):
        """Return every solution found."""
        return self.return_solutions and self.max_solutions > 0

    @property
    def keeps_last_solution(self):
        """Return only the last solution found."""
        return self.return_solutions and self.max_solutions == 0

    @property
    def keeps_domains(self):
        """Return the domains of all solutions, whatever return_solutions is."""
        return self.max_solutions == 0


class _Details(dict):
    """A read-only dictionary that can be pickled, copied and passed to asdict."""

    def _read_only(self, *args, **kwargs):
        raise TypeError("the details of a result are read-only")

    __setitem__ = __delitem__ = __ior__ = _read_only
    clear = pop = popitem = setdefault = update = _read_only

    def __reduce__(self):
        return _Details, (dict(self),)


@dataclass(frozen=True)
class SolveResult:
    """The outcome of one puzzle.

    solutions holds row-major grids, each a tuple of size ** 2 values: those
    found, or only the last one when every solution is counted.
    details holds backend-specific statistics (for example native node
    counts); its keys are not part of the contract.
    domains holds, for each cell in row-major order, the ascending values it
    has in the solutions found. It is set when every solution is counted
    (max_solutions 0) and None otherwise, or if the backend does not support
    it. When exhausted, these are the smallest domains that keep every
    solution; without a solution they are all empty.
    """

    status: Status
    solution_count: int
    solutions: tuple = ()
    backend: str = ""
    details: Mapping = field(default_factory=dict)
    domains: tuple = None

    def __post_init__(self):
        object.__setattr__(self, "status", Status(self.status))
        if isinstance(self.solution_count, bool):
            raise TypeError("solution_count must be an integer")
        object.__setattr__(self, "solution_count", index(self.solution_count))
        object.__setattr__(self, "solutions", tuple(tuple(grid) for grid in self.solutions))
        object.__setattr__(self, "details", _Details(self.details))
        if self.domains is not None:
            object.__setattr__(self, "domains", tuple(tuple(cell) for cell in self.domains))
        if self.solution_count < 0 or len(self.solutions) > self.solution_count:
            raise ValueError("solution_count must cover the returned solutions")

    @property
    def exhausted(self):
        """True when solution_count is the exact number of solutions."""
        return self.status is Status.COMPLETE

    @property
    def unique(self):
        return self.exhausted and self.solution_count == 1


def _visible(heights):
    seen = tallest = 0
    for height in heights:
        if height > tallest:
            seen, tallest = seen + 1, height
    return seen


def check_solution(puzzle, grid):
    """Return True when grid (row-major) solves puzzle: a Latin square that
    keeps the givens and matches every clue."""
    n = puzzle.size
    cells = tuple(grid)
    if len(cells) != n * n or any(isinstance(v, bool) or v not in range(1, n + 1) for v in cells):
        return False
    rows = [cells[r * n:(r + 1) * n] for r in range(n)]
    columns = [tuple(row[c] for row in rows) for c in range(n)]
    full = set(range(1, n + 1))
    if any(set(line) != full for line in rows + columns):
        return False
    if any(given and given != value for given, value in zip(puzzle.givens, cells)):
        return False
    lines = (columns, [c[::-1] for c in columns], rows, [r[::-1] for r in rows])
    for side, views in enumerate(lines):
        for i, view in enumerate(views):
            clue = puzzle.clues[side * n + i]
            if clue and _visible(view) != clue:
                return False
    return True
