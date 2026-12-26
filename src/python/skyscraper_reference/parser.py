from typing import List
from skyscraper_reference.models import Puzzle

class PuzzleParseError(ValueError):
    """Custom exception raised for puzzle parsing errors."""
    pass

def parse_puzzle_input(input_args: List[str]) -> Puzzle:
    """The puzzle of a clue text and an optional given text."""
    if not input_args:
        raise PuzzleParseError("No input arguments provided.")
    if len(input_args) > 2:
        raise PuzzleParseError("Expected the clues and optional givens, each in quotes.")

    return _from_sequences(*input_args)

def _check_range(name: str, values: List[int], n: int):
    for value in values:
        if not 0 <= value <= n:
            raise PuzzleParseError(f"{name} must be between 0 and {n}, got {value}.")

def _from_sequences(edge_str: str, grid_str: str = "") -> Puzzle:
    try:
        edges = [int(x) for x in edge_str.split()]
    except ValueError as e:
        raise PuzzleParseError(f"Invalid integer format in clues: {e}")

    if not edges or len(edges) % 4 != 0:
        raise PuzzleParseError(f"Clue size ({len(edges)}) must be a non-zero multiple of 4.")

    n = len(edges) // 4
    _check_range("Clues", edges, n)
    clues = {"N": edges[0:n], "S": edges[n:2*n], "W": edges[2*n:3*n], "E": edges[3*n:4*n]}
    grid = [[0] * n for _ in range(n)]

    if grid_str.strip():
        try:
            grid_flat = [int(x) for x in grid_str.split()]
        except ValueError as e:
            raise PuzzleParseError(f"Invalid integer format in grid: {e}")
        if len(grid_flat) != n * n:
            raise PuzzleParseError(f"Configuration requires {n*n} cells, got {len(grid_flat)}.")
        _check_range("Givens", grid_flat, n)
        grid = [grid_flat[i * n : (i + 1) * n] for i in range(n)]

    return Puzzle(n, clues, grid)
