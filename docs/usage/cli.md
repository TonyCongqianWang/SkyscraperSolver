# Command line

Build the solver with `make`, see the [main README](../../README.MD).

```
skyscraper_solver [-s <max_solutions>] "<clues>" ["<givens>"]
skyscraper_solver [-s <max_solutions>] --stdin
```

The order of the clues and givens is described in
[Ways to use the solver](README.md#puzzles). Put each of them in quotes.

## One puzzle

```sh
./skyscraper_solver -s 2 "3 2 1 2 2 3 2 1 2 2 1 4 2 3 3 1"
```

```
Max solutions: 2
Solutions found: 1
Nodes visited: 1
Clue checks: 8
Cells checked: 20
2 1 4 3
3 4 2 1
4 3 1 2
1 2 3 4
```

It was asked for two solutions and found one, so this is the only one. The counts
in between tell how large the search was, see
[Counting the work](../how-it-works.md#counting-the-work). If there are several
solutions, an empty line separates them. If there is none, `Solutions found` is 0
and no grid follows.

## Number of solutions

`-s` must come before the clues. Its value is a whole number that fits into 64
bits; without `-s` it is 1.

- A positive number stops the search after that many solutions, and prints them.
  They are kept in memory until the search ends. Room for them is made as they
  are found, so a high limit alone costs nothing.
- `-s 0` counts all solutions and prints the last one. Below it, `Domains:` lists
  the values that each cell has in at least one solution:

```sh
./skyscraper_solver -s 0 "0 2 0 0 0 0 0 0 0 3 0 0 0 0 0 1"
```

```
Max solutions: 0
Solutions found: 3
Nodes visited: 3
Clue checks: 4
Cells checked: 8
4 3 1 2
1 2 4 3
2 4 3 1
3 1 2 4

Domains:
 ...4 ..3. 12.. 12..
 1... .2.. ...4 ..3.
 .23. ...4 123. 12..
 .23. 1... .23. ...4
```

Each block is a cell, and a dot stands for a value that no solution has there. The
third cell of the first row is 1 or 2. The block is left out if there is no
solution.

## Many puzzles

`--stdin` reads one puzzle per line. The results are framed by numbered markers:

```sh
./skyscraper_solver -s 2 --stdin < puzzle_bank/ci/benchmarkSet7_python20.txt
```

```
--- INSTANCE 1 ---
Max solutions: 2
Solutions found: 2
...
--- END_OF_INSTANCE ---
--- INSTANCE 2 ---
...
```

- Only `-s` can be combined with `--stdin`. It may be before or after it, and
  holds for all puzzles.
- Blank lines are skipped. All other lines count, also invalid ones, so number n
  is always the nth line that is not blank.
- A line can have up to 4095 bytes.
- The result of each puzzle is written as soon as it is solved, so another program
  can send puzzles one at a time.
- If a puzzle fails, there is nothing between its markers and the solver goes on
  with the next line.

## Errors

Errors go to stderr as `Error: <message>`, with `--stdin` as
`Error (<number of the puzzle>): <message>`. Examples are a wrong number of clues,
or givens that repeat a value in a row.

If there is not enough memory for the solutions, there is an error instead of a
result. If the output cannot be written, for example because the disk is full, the
solver stops with an error and exit status 1.

The exit status is 0 if everything went well, also if a puzzle has no solution, and
not 0 otherwise. With `--stdin` it is 1 at the end if any puzzle failed.

## Other builds

- `make PROFILE=x86-64-v3` builds a faster `skyscraper_solver_x86-64-v3` for x86-64
  CPUs from 2013 on. It does not run on older ones.
- `make instrumented` builds `skyscraper_solver_work`, which also prints counters
  for [calibration](../development/work-calibration.md).
- `make debug` builds `skyscraper_solver_debug` with sanitizers.
