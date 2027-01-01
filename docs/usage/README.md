# Ways to use the solver

| You want to | Use | Needs |
|---|---|---|
| try it without installing anything | the [demo in your browser](https://tonycongqianwang.github.io/SkyscraperSolver/demo/) | a browser |
| solve single puzzles or files of puzzles | the [command line](cli.md) | a C compiler and `make` |
| solve puzzles in Python, or compare with Z3 and CP-SAT | the [`skyscraper` package](python-api.md) | Python 3.11 and a C compiler for this solver |
| solve large batches in Python, with budgets, counters or several threads | [`skyscraper_native`](../../src/python/skyscraper_native/README.md) | the same |
| build the solver into your own program | the [C API](c-api.md) | a C compiler (GCC or clang; GCC 12 or later for other processors than x86-64) |
| use the solver on a website | the WebAssembly build, see [below](#in-the-browser) | nothing, or Emscripten to build it |

All of them run the same solver, except for the Z3 and CP-SAT backends of the
Python package.

## Puzzles

The size is the number of rows, from 1 to 9. A puzzle has two parts:

- **Clues:** 4 × size numbers, in the order top, bottom, left, right. Top and
  bottom go from left to right, left and right from top to bottom. 0 stands for
  a missing clue.
- **Givens** (optional): size × size numbers, row by row, for cells that are
  already filled. 0 stands for an empty cell.

As text, the numbers are separated by spaces. This is a puzzle of size 4 with its
solution, `3 2 1 2 2 3 2 1 2 2 1 4 2 3 3 1`:

```
      3 2 1 2
    +---------+
  2 | 2 1 4 3 | 2
  2 | 3 4 2 1 | 3
  1 | 4 3 1 2 | 3
  4 | 1 2 3 4 | 1
    +---------+
      2 3 2 1
```

A file has one puzzle per line, with each part in quotes:

```
"3 2 1 2 2 3 2 1 2 2 1 4 2 3 3 1"
"0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0" "1 2 3 4 0 0 0 0 0 0 0 0 0 0 0 0"
```

## How many solutions

Every interface has a limit for the number of solutions:

| Limit | The solver | Use it to |
|---|---|---|
| 1 (default of the command line and `skyscraper`) | stops at the first solution | get a solution |
| 2 | stops at the second one | check that a solution is the only one |
| 0 | counts all solutions, and keeps only the last one | get the exact count, and the values each cell can have |

Puzzles with few clues can have so many solutions that counting them does not end
in a reasonable time. The browser build only takes limits from 1 to 100.

## In the browser

`solver.js` and `solver.wasm` are published
[with the website](https://tonycongqianwang.github.io/SkyscraperSolver/assets/solver/),
where you also find an example. `make wasm` builds them from the sources. They need
a browser with WebAssembly SIMD (2021 onwards, Safari 2023) and have one function, `solve_web(clues, givens, max_solutions)`, which takes the two texts
above and returns

```
count|nodes|size|first_solution|clue_checks|cells_checked
```

or `ERR:` and a message. The call blocks until the search ends, so a page should
run it in a worker, as [web/worker.js](../../web/worker.js) does.
