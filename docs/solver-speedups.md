# Solver speedups: line support, branching and setup

_Experiment report. The benchmark driver (`scratch/bench/`) is git-ignored and not in the repository._

**Goal:** cut the shifted geometric mean (SGM) time on the training puzzles by 70% against the state of the open pull requests, without timeouts and without a much heavier tail.

**Answer:** sizes 5 to 9 take 70% to 73% less time (size 8: 69.6%). Nothing timed out, and the 99.9th percentile is less than half of what it was at every size. At size 9, about 3 in 10,000 single puzzles are more than 5x slower, the worst 33x (17 ms).

## Setup

- **Baseline:** commit `d562f84`, with value probing and the recalibrated parameters. Against the state before value probing (`82a69e3`) the changes gain about the same.
- **Puzzles:** drawn from `puzzle_bank/tuning_data`, `max_solutions=2`, 1 s CPU budget per puzzle. Parameters were chosen on training puzzles only, before value probing replaced the lookahead, and not searched again since; the second training sample and the validation puzzles are held out.
- **Builds:** `native_fixed` as built by `skyscraper_native.build`, both versions.
- **Timing:** both solvers run in one process on one thread, alternating every 1000 puzzles, on a shared 4-core cloud machine. The fastest of three repetitions counts; puzzles that looked more than 1.8x slower were timed three more times.
- **SGM shifts:** 28, 130, 330, 840 and 2200 µs for sizes 5 to 9.

## Results

| Size | Train SGM, before | after | Train | Held-out train | Validation |
|---|---|---|---|---|---|
| 5 | 12.9 µs | 3.9 µs | −70.1% | −69.9% | −69.9% |
| 6 | 30.7 µs | 9.2 µs | −70.0% | −69.9% | −69.8% |
| 7 | 67.9 µs | 20.3 µs | −70.1% | −70.1% | −70.2% |
| 8 | 169.9 µs | 51.6 µs | −69.6% | −69.6% | −69.3% |
| 9 | 383.8 µs | 102.5 µs | −73.3% | −73.2% | −72.8% |

Train has 10,000, 10,000, 20,000, 20,000 and 15,000 puzzles for sizes 5 to 9, the held-out sample 30,000 per size (two repetitions), validation as many as train. Repeated runs differ by about half a point.

| Size | p99.9 before (train / held-out / validation) | p99.9 after | Worst single puzzle | Puzzles over 5x |
|---|---|---|---|---|
| 5 | 35 / 31 / 30 µs | 11 / 11 / 12 µs | 0.8x | 0 |
| 6 | 89 / 79 / 74 µs | 26 / 26 / 23 µs | 0.9x | 0 |
| 7 | 187 / 188 / 186 µs | 68 / 68 / 63 µs | 1.5x | 0 |
| 8 | 960 / 911 / 1089 µs | 224 / 243 / 246 µs | 4.3x | 0 |
| 9 | 2276 / 2583 / 2652 µs | 833 / 957 / 1125 µs | 33.4x | 19 of 60,000 |

- **Answers:** both solvers reported the same status and number of solutions on every puzzle.
- **Slowest puzzle after the change:** 17 ms (size 9, validation), against 25 ms before (held-out sample).
- **`max_solutions=1`:** 68% to 74% less, by size.
- **Enumerating all solutions gains less:** on training puzzles about 66% at size 5, 50% at size 6 and 28% at size 7 (200 puzzles). Size 8 was not measured with a budget long enough to finish.
- **Benchmark sets:** `7_easy500` −69%, `8_easy50` −66%, `9_small` −68%, the size 7 and 8 infeasible sets −84% and −89%.

## What changed

- **Line tables, up to size 8** (`line_table.h`). The permutations of a line are grouped by clue pair, with one bit set per height and position. Exact support takes a few word operations per removed candidate. On lines with few permutations this costs as much as the clue-bound check and replaces it.
- **Interval relaxation for wide lines** (`line_interval.h`). A line with many candidates keeps only the occupied interval instead of the occupied positions. The result is a superset of the exact support at a small fixed cost. `CP_INTERVAL_MIN_WIDTH` sets the switch.
- **No candidate cache.** Branching used to keep a sorted list of transitions with its own refresh, rescore and sort periods. Now every branching step scores all open transitions in 16-bit integers. This removed the cache code and 14 parameters (`SEL_PERIOD_*`, `SEL_CACHE_*`).
- **Running line entropies.** Each removal updates the entropy of its lines, so the schedules read them instead of adding them up.
- **Root domain in one pass.** The clue bounds and the givens' singles come from precomputed masks, and all tables that depend only on the size are kept between puzzles.
- **Cheaper CPU budgets.** The CPU clock is a system call and was read at every main node. The wall clock now rules out expiry first. A budget still never ends early; it can end up to 0.1% late.
- **Tuning.** The parameters were searched again for the new costs.

## Things to know

- **Building the line table** costs about 35 µs at size 6, 0.3 ms at size 7 and 0.7 ms at size 8, once per solver instance and again when the size changes. A single command-line solve pays it in full, and so does a batch that alternates sizes.
- **Memory:** a solver instance grew by about 0.5 MB, almost all of it the line table.
- **Benchmarks without a CPU budget** do not see the clock savings and gain about one point less.
- **Recalibrate before tuning:** the work model and the SGM reference times describe the old solver. Several work counters stay 0 and two have a new meaning (`work_instrumentation.h`).
- **Some new defaults sit at a bound** of their range, for example `WEIGHT_TOTAL_SCALE_LE7` and `_S8`, `MIN_ENTROPY_SCALE_S8` and `EFFECTIVE_DEPTH_C0`. A new sweep may want wider ranges.

## Tried without gain

- Branch-free and constant-count variants of the DP kernel, and removing candidates from a line in bulk.
- A memo table for line support: at most 3% of the calls hit it.
- Hall-type pruning of positions a height must take: 2–3% at best.
- `-O3`: about 6% faster at sizes 5 to 7, nothing at size 8 and 5–10% slower at size 9, so the flags stay as decided in [performance.md](performance.md). Profile-guided optimization gained nothing.
