# Solver speedups: line support, branching and setup

_Experiment report. The benchmark driver (`scratch/bench/`) is git-ignored and not in the repository._

**Goal:** cut the shifted geometric mean (SGM) time on the training puzzles by 70% against the state of the open pull requests, without timeouts and without a much heavier tail.

**Answer:** every size from 5 to 9 takes about 70% less time, size 9 about 74%. Nothing timed out, and the 99.9th percentile is less than half of what it was at every size. At size 9, about 3 to 4 in 10,000 single puzzles are more than 5x slower, the worst 34x (17 ms). A 90% reduction was the next goal and was not reached; see "What 90% would take".

## Setup

- **Baseline:** commit `d562f84`, with value probing and the recalibrated parameters.
- **Puzzles:** drawn from `puzzle_bank/tuning_data`, `max_solutions=2`. Parameters were chosen on training puzzles only; the second training sample and the validation puzzles are held out from that. A second sweep after the simplification confirmed no change on fresh puzzles.
- **Builds:** `native_fixed` as built by `skyscraper_native.build`, both versions.
- **Timing:** both solvers run in one process on one thread, alternating, on a shared 4-core cloud machine. The faster of two repetitions counts. A limit of 2,000,000 nodes per puzzle, never reached, stands in for a timeout.
- **SGM shifts:** 28, 130, 330, 840 and 2200 µs for sizes 5 to 9.

## Results

| Size | Train SGM, before | after | Train | Held-out train | Validation |
|---|---|---|---|---|---|
| 5 | 12.3 µs | 3.7 µs | −70.0% | −70.8% | −69.8% |
| 6 | 28.8 µs | 8.7 µs | −69.9% | −70.0% | −70.1% |
| 7 | 68.7 µs | 20.3 µs | −70.5% | −70.4% | −70.2% |
| 8 | 171.0 µs | 51.1 µs | −70.1% | −70.3% | −70.0% |
| 9 | 376.7 µs | 100.0 µs | −73.5% | −74.2% | −74.3% |

Each sample has 10,000 puzzles for sizes 5 and 6 and 15,000 for sizes 7 to 9 (held-out size 9: 30,000). Repeated runs differ by about half a point.

| Size | p99.9 before (train / held-out / validation) | p99.9 after | Worst single puzzle | Puzzles over 5x |
|---|---|---|---|---|
| 5 | 32 / 30 / 30 µs | 10 / 11 / 11 µs | 1.9x | 0 |
| 6 | 81 / 73 / 77 µs | 26 / 25 / 27 µs | 1.0x | 0 |
| 7 | 185 / 183 / 166 µs | 67 / 65 / 63 µs | 1.9x | 0 |
| 8 | 837 / 792 / 922 µs | 216 / 250 / 234 µs | 3.3x | 0 |
| 9 | 2229 / 2515 / 2616 µs | 772 / 921 / 852 µs | 34.1x | 21 of 60,000 |

- **Answers:** both solvers reported the same status and number of solutions on every puzzle.
- **Slowest puzzle after the change:** 17 ms (size 9, validation), against 24 ms before (held-out sample).

These figures are from the version before value probing and the scheduled pass were removed and were not repeated:

- **`max_solutions=1`:** 68% to 74% less, by size.
- **Enumerating all solutions gains less:** on training puzzles about 66% at size 5, 50% at size 6 and 28% at size 7 (200 puzzles). Size 8 was not measured with a budget long enough to finish.
- **Benchmark sets:** `7_easy500` −69%, `8_easy50` −66%, `9_small` −68%, the size 7 and 8 infeasible sets −84% and −89%.

## What changed

- **Line tables, up to size 8** (`line_table.h`). The permutations of a line are grouped by clue pair, with one bit set per height and position. Exact support takes a few word operations per removed candidate. On lines with few permutations this costs as much as the clue-bound check and replaces it.
- **Interval relaxation for wide lines** (`line_interval.h`). A line with many candidates keeps only the occupied interval instead of the occupied positions. The result is a superset of the exact support at a small fixed cost. `CP_INTERVAL_MIN_WIDTH` sets the switch.
- **No candidate cache.** Branching used to keep a sorted list of transitions with its own refresh, rescore and sort periods. Now every branching step scores all open transitions in 16-bit integers. This removed the cache code and 14 parameters (`SEL_PERIOD_*`, `SEL_CACHE_*`).
- **Running line entropies.** Each removal updates the entropy of its lines, so the branching score reads them instead of adding them up.
- **No scheduled pass, no value probing.** Line support on the lines an assignment changed makes both redundant ([line-support.md](line-support.md)). This is a simplification rather than a speedup, except at size 9 (4–9% less time).
- **Root domain in one pass.** The clue bounds and the givens' singles come from precomputed masks, and all tables that depend only on the size are kept between puzzles.
- **No clock in the solver.** The CPU clock is a system call and was read at every main node. Time limits are now the runner's job: it stops the solver through the stop flag.
- **Tuning.** The parameters were searched again for the new costs.

## Things to know

- **Building the line table** costs about 35 µs at size 6, 0.3 ms at size 7 and 0.7 ms at size 8, once per solver instance and again when the size changes. A single command-line solve pays it in full, and so does a batch that alternates sizes.
- **Memory:** a solver instance grew by about 0.5 MB, almost all of it the line table.
- **Recalibrate before tuning:** the work model and the SGM reference times describe the old solver. Several work counters stay 0 and two have a new meaning (`work_instrumentation.h`).
- **Some new defaults sit at a bound** of their range, for example `WEIGHT_TOTAL_SCALE_LE7` and `_S8`, `MIN_ENTROPY_SCALE_S8` and `EFFECTIVE_DEPTH_C0`. A new sweep may want wider ranges.

## What 90% would take

At 90% less time a size 5 puzzle would take 1.2 µs and a size 9 puzzle 38 µs. Fewer nodes cannot get there: the geometric mean is already 2, 4, 8, 13 and 26 nodes for sizes 5 to 9. Setup and the root domain are about a third of the time at size 5, 10% at size 7 and 3% at size 9; the rest is the search, spread over line support, singles and scoring. So the cost per node would have to fall to a third.

A separate prototype shows what a new core could do. It packs a line into one machine word and builds permutation lists on demand, without entropy bookkeeping, work counters or tuning parameters:

| Size | This solver | Prototype |
|---|---|---|
| 5 | −70% | −87% |
| 6 | −70% | −84% |
| 7 | −70% | −80% |
| 8 | −70% | −64% |

(4,000 training puzzles per size, best of three; size 9 was not measured.) It misses 90% too, loses at size 8, and would be a second solver to maintain, so it was not adopted.

## Tried without gain

- Lists of the remaining permutations of each line, kept along the search: 4% faster to 26% slower.

- Branch-free and constant-count variants of the DP kernel, and removing candidates from a line in bulk.
- A memo table for line support: at most 3% of the calls hit it.
- Hall-type pruning of positions a height must take: 2–3% at best.
- `-O3`: about 6% faster at sizes 5 to 7, nothing at size 8 and 5–10% slower at size 9, so the flags stay as decided in [performance.md](performance.md). Profile-guided optimization gained nothing.
