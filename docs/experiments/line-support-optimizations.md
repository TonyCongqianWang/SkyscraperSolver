# Line-support and clue-check optimization experiments

_Experiment report as of commit `5329d68`. Timings are from that commit on the machine below. The experiment scripts (`scratch/lsexp/`) are git-ignored and not in the repository._

_The kernel has been rewritten since: the side-mask table, the generation stamps and `t_constraint_bounds` described here are gone. See [solver-speedups.md](solver-speedups.md)._

**Question:** can the exact line-support kernel from #104 produce identical pruning with less work and lower runtime, without giving up its simplicity and cache behaviour? A second question: can the ordinary clue-bound check get cheaper, so that it doesn't distort the line-support/check balance that tuning relies on?

**Answer:** yes. Two small kernel changes make a line-support call 20–26% faster:
- branchless support gathering;
- a table of side masks.

A single-read rewrite of the clue check halves its cost. Together they make the solver **14–20% faster end to end** on every benchmark set, with byte-identical output, node counts and work counters. Every proposal that prunes states or count pairs was slower in practice, or redundant once the branch fix was in.

## Setup

| | |
|---|---|
| Baseline | `d01290a` (`claude/fixed-cell-mask`, #106). Its kernel is #104's kernel at `eda0bdb` |
| Machine | Intel Core i5-1245U (12th gen), 12 MiB L3, Linux 7.0, gcc `-O2 -flto` |
| Hardware counters | Not available: `perf_event_paranoid` is 4 and there is no root access. Branch-miss claims below are inferred from timing, not measured |
| Line inputs | Every `line_support_solve` input, recorded with a link-time wrapper (`-Wl,--wrap`) during real solver runs: size 7/8/9 single-solution, size 7/8 enumeration, size 8 hard enumeration, and the infeasible size 7/8 sets. About 680k lines in total (enumeration sets were sampled) |
| Check inputs | The cell domains, placed flags and clues of every dirty-line clue check in the same runs, sampled on the large sets: about 5.5M lines (5.54M; per-set counts in the clue-check table below) |

The scripts lived in `scratch/lsexp/` (git-ignored) and are not in the repository:
- `capture.c`: the recording wrappers.
- `kx.c`: a copy of the kernel with compile-time switches for every experiment.
- `bench.c`: replays the captured lines. It checks each variant against the real kernel, then times an unmodified copy (A) against the variant (B) in alternating AB/BA rounds, 9 rounds, median, pinned to one core.
- `stats.c`: state and transition counts.
- `kc.c` and `chkbench.c`: the clue-check rewrite and its replay bench.
- `e2e.py`: end-to-end runs. It solves batches over `--stdin`, reads the output in one go, and alternates AB/BA rounds.

**Noise floor.** An A/A run (the same code in both slots) differs by −1.5% to +0.5%, with a slight bias toward the second slot. Changes within ±2.5% are treated as noise.

## Baseline characterization (per call)

| Set | Reachable sets | Forward transitions | Zero-contribution transitions | Zero backward transitions | Sets with nonzero backward counts | Rejected by final-target check |
|---|---|---|---|---|---|---|
| Size 7 single | 49.4 | 130 | 5.6% | 2.4% | 98.0% | 0.02% |
| Size 8 single | 62.8 | 174 | 4.6% | 6.1% | 94.5% | 0.02% |
| Size 8 hard enumeration | 31.2 | 69 | 2.7% | 8.5% | 93.0% | 0.01% |
| Size 9 L2 | 123.9 | 411 | 5.1% | 5.2% | 95.2% | 0.04% |
| Size 9 L3 | 126.3 | 418 | 5.4% | 5.6% | 94.8% | 0.09% |
| Infeasible size 8 | 96.6 | 308 | 8.2% | 1.3% | 98.9% | 2.33% |

What this means for the proposals:
- **Little dead work.** Only 3–8% of forward transitions produce an empty count mask, and only about 1% of sets end up with no forward counts (state skipping, B1).
- **The final-target check almost never fires,** except on the infeasible set.
- **Geometric bounds** (both min and max, C3) would remove 19% of the size-9 sets, 20% of forward transitions and 27% of backward transitions; on size 8 hard enumeration, 12% of sets.
- **The ceiling for any pruning of dead states is low.** Since 93–99% of sets carry nonzero backward counts, perfect pruning could remove at most about 5–12% of sets.

## Kernel experiments (replayed lines, change in time per call)

| Experiment | Size 9 L2 | Size 9 L3 | Size 8 hard | Size 8 single | Size 7 single | Infeasible 8 |
|---|---|---|---|---|---|---|
| A/A (noise) | −1.1% | −1.1% | −0.3% | −1.5% | −0.7% | 0.0% |
| A: final-target check | −3.1% | −2.8% | −2.1% | −1.0% | −0.9% | −1.3% |
| B1: skip sets with zero forward counts | +6.1% | +6.3% | +4.2% | +5.2% | +4.2% | +4.1% |
| B2: register only nonzero contributions, walk live transitions | +9.0% | +7.3% | +7.8% | +8.2% | +9.4% | +7.1% |
| C3: geometric filter alone | +9.8% | +8.3% | +14.0% | +9.0% | +9.4% | +9.5% |
| B2 + C3, filter at successor | −8.1% | −8.6% | +0.8% | −9.1% | −9.0% | −13.3% |
| B2 + C3, filter at expansion | −3.1% | −3.2% | +10.4% | +0.1% | +0.7% | −5.7% |
| B2 + C1 (max bounds only) | +7.5% | +6.7% | +12.8% | +7.0% | +7.0% | +5.0% |
| B2 + C2 (min bounds only) | +0.7% | +0.5% | +11.0% | +3.5% | +2.3% | −1.1% |
| D: side-mask table | −4.9% | −4.6% | −6.2% | −5.7% | −6.8% | −7.9% |
| F1: branchless support gathering | −13.0% | −13.9% | −13.0% | −16.0% | −19.0% | −12.9% |
| **F1 + D** | **−19.2%** | **−19.4%** | **−21.0%** | **−22.2%** | **−25.3%** | **−19.3%** |
| F1 + D + A | −18.8% | −18.8% | −20.1% | −21.4% | −24.9% | −21.2% |
| F1 + D + B2 + C3 | −10.6% | −11.7% | −3.6% | −10.8% | −11.9% | −11.8% |
| F1 + D + B2 + C3, per-set geometric mask (E) | −10.2% | −10.6% | −1.8% | −9.2% | −10.2% | −12.6% |
| F1 + D + B1 + C3 | −14.9% | −15.2% | −5.5% | −14.3% | −15.5% | −16.6% |
| F1 + D + branchless set registration (H1) | −16.7% | −14.3% | −19.0% | −20.6% | −24.1% | −15.9% |

Every variant matched the real kernel on every captured line: the same feasibility, and the same support on feasible lines.

### Findings
- **F1, branchless support gathering (kept).** `if (from & back) supp |= bit` sat in the backward pass's innermost loop. Whether a placement links a reachable count to a completing one is close to random, so this branch mispredicted constantly. Gathering `((fwd & back) != 0) << pos` in a local, and storing it once per set, removes that branch. This is the single largest gain.
- **D, side-mask table (kept).** The negate-and-fill sequence was not free. A 512-entry `const` table (2 KiB, read-only) beats it on every set, on top of F1 too.
- **A, final-target check (rejected).** It rejects at most 0.1% of calls on real search lines. Its 1–3% gain alone falls within noise once F1 and D are in, and it only shows on the infeasible set.
- **B, skipping zero-count sets and transitions (rejected).** The extra test costs more than the 3–8% of work it removes.
- **B2 + C, geometric bounds (rejected).** These are the only pruning ideas that paid alone, and only because each transition they removed also removed one mispredicted support branch. Once F1 removes that branch, the bound computation, the extra test and the live-transition bookkeeping cost more than the 20–27% of transitions they save. That holds whether the filter is applied at the successor or at expansion. The per-set geometric mask (E), computed once from a set's extremes, doesn't change that. Either bound alone is weaker and slower.
- **H1, branchless registration (rejected).** Unconditional list writes and masked table stores are slower than the "already visited this call" branch, which is predictable enough.
- **G, domain-aware bounds (not implemented).** The cheap geometric bounds already fail to pay, and at most about 5–12% of sets are dead. Stronger bounds cost more per set, so they cannot win here.

### Correctness of what was kept
- **F1** computes the same bitwise OR as before, only without a branch.
- **D's table** is generated from the formula, and `line_support_harness.c` checks all 512 entries against it.
- **Oracle coverage.** The brute-force permutation oracle now covers 1.72M cases:
  - exhaustive for size ≤ 4, including empty domains and every clue pair;
  - randomized up to size 9;
  - **new:** feasible-biased lines built around a random permutation, with its clues (one sometimes dropped) plus extra candidates;
  - **new:** one workspace taken across a generation-stamp wraparound, with the size and clues changing on every call.
- **Sanitizers.** ASan and UBSan are clean on the harness and on instrumented solver runs over all sets, including the infeasible ones.

## Clue-bound check

`process_dirty_line` used to check each clue direction separately, through shared solver state:
1. `set_active_constraint` copied the line's constraint pair into `constr_bounds`.
2. `check_active_constr` walked the cells through `update_constr_bounds` and `get_cell_bounds`, with separate paths for placed and unplaced cells.
3. `reverse_constr_direction` swapped the clues and reset the bounds for the second pass.

`check_line_clues` instead reads each cell's lowest and highest candidate once, as one `bit_span` table lookup. It lays the values out from both ends and scans each clue with the bounds in locals.

**Why the verdict is the same.** A placed cell is always a singleton domain at check time, and for a singleton the two former paths update the bounds identically. Placed cells can therefore share the unplaced path. The scan stops, and fails, under the same conditions as before.

| Set | Lines checked | Old | New | Change |
|---|---|---|---|---|
| Size 7 single | 1.27M | 56.3 ns | 27.1 ns | −51.9% |
| Size 7 enumeration | 267k | 54.2 ns | 31.8 ns | −41.3% |
| Size 8 single | 839k | 62.8 ns | 31.6 ns | −49.8% |
| Size 8 hard enumeration | 1.5M | 47.7 ns | 29.3 ns | −38.6% |
| Size 9 L2 | 752k | 77.3 ns | 36.0 ns | −53.4% |
| Size 9 L3 | 843k | 78.6 ns | 34.8 ns | −55.7% |
| Infeasible 8 | 66k | 66.9 ns | 29.5 ns | −55.9% |

Times exclude the cost of loading the captured domains. All 5.54M replayed checks give the same verdict. That replay is not in the repository; `line_support_harness.c` now checks the new check's verdicts against its brute-force oracle instead: it never rejects a line that has a valid permutation, it is exact on a placed line, and a clue of 1 or of the size fails at once when the nearest cell rules it out.

A branchless form of the scan is slower (−23% to −43% against the old check, against −39% to −56% for the branchy rewrite), so the scan keeps its branches.

## End to end

The base (`d01290a`) is compared with this branch. Each arm solves the same puzzles in 4 parallel `--stdin` batches. Rounds alternate AB/BA (6 rounds), and the table shows the median total wall time. Output, including solution counts, is identical in every set. No instance hit a timeout; none is configured.

| Set | Puzzles | Base | Branch | Change |
|---|---|---|---|---|
| Size 7 single | 3000 | 2.20 s | 1.84 s | −16.6% |
| Size 7 enumeration | 1500 | 17.2 s | 14.8 s | −13.7% |
| Size 8 single | 1000 | 1.80 s | 1.47 s | −18.1% |
| Size 8 easy/medium enumeration | 96 | 17.5 s | 14.4 s | −17.9% |
| Size 8 hard enumeration | 58 | 138 s | 117 s | −15.2% |
| Size 9 L2 | 1000 | 4.94 s | 3.95 s | −20.1% |
| Size 9 L3 | 800 | 4.46 s | 3.56 s | −20.1% |
| Infeasible 7 + 8 | 316 | 0.06 s | 0.06 s | −9% (too short to resolve) |

**Ablation, pinned to one core.** One batch per build per round, 6 rounds, with the build order rotated each round. Median wall time:

| Set | Puzzles | Base | Kernel only (F1 + D) | Branch (+ check) |
|---|---|---|---|---|
| Size 7 single | 1500 | 0.90 s | −3.2% | −18.2% |
| Size 8 single | 500 | 0.52 s | −4.8% | −18.5% |
| Size 8 easy/medium enumeration | 24 | 2.42 s | +0.4% | −15.7% |
| Size 9 L2 | 400 | 1.24 s | −6.7% | −20.1% |
| Size 9 L3 | 400 | 1.45 s | −7.4% | −21.9% |

- **The kernel's end-to-end share matches expectations.** On the size-9 L3 puzzles the previous work model gives line support about 27% of the per-puzzle work (excluding the per-run intercept). 27% × 20–26% ≈ 5–7%; the measured gain is 7.4%.
- **The clue check mattered far more than the model said.** It contributes 12–16 points, where the previous model puts all check counters at 9–12% of the work on single-solution sets (size-9 L3: 12%, so halving it predicts about 6%, against 14.5 points measured). The old path's per-direction copies and resets of `constr_bounds` were not attached to any check counter. The old check was therefore roughly twice as expensive as the model credited, which is exactly the skew that would mislead tuning.
- **An earlier 4-worker ablation was discarded.** Its base ran about 10% slower than in the main run, the size-9 L2 and L3 results disagreed (+1.6% against −12.5%), and its ranges overlapped widely.

Validation output, node counts and all 48 work counters are identical to the base on all 24,302 validation instances.

## Memory and cache

- **Kernel.** The workspace (`t_line_support`) is unchanged. The table adds 2 KiB of read-only data, which shares L1 comfortably with the workspace's hot tables.
- **Check.** It no longer keeps per-direction bounds in `t_constraint_bounds`, which now holds only the active constraint pair, and needs only two 9-byte stack arrays per call.
- **No heap use or recursion** was added.

## Work counters and calibration

- **Counts unchanged.** Every counter counts exactly what it counted before; the schema and all counts are unchanged.
- **Costs per count changed:**
  - **Line support.** F1 removes a mispredicted branch per backward transition (`dp_suffix_candidate_scan` and `propagate_dp_update`). D makes every expanded and collected set cheaper (`dp_candidate_check` and `propagate_dp_update`).
  - **Check.** `constraint_check_call` and `constraint_check_cell` are about half as expensive. `constraint_check_unset_cell` no longer has a path of its own, so its marginal cost should fall to about zero.
- **Recalibrated.** The deployed model was refitted on this branch (four Kaggle seeds, commit `5329d68`; see `docs/development/work-calibration.md`). Held-out MAE halves (11.0 → 5.5 ms) and R² rises from 0.983 to 0.993 on the same rows; ranking accuracy is unchanged (0.967 → 0.969).
- **Shares under the new model.** Predicted share of per-puzzle work (intercept excluded):

  | Set | Line support, old → new | Clue check, old → new |
  |---|---|---|
  | Size 7 single | 2.7% → 1.5% | 11.3% → 6.6% |
  | Size 8 single | 15.2% → 8.8% | 9.5% → 5.8% |
  | Size 8 easy/medium enumeration | 2.6% → 2.3% | 24.6% → 26.5% |
  | Size 9 L2 | 26.4% → 18.8% | 11.7% → 8.3% |
  | Size 9 L3 | 27.6% → 20.3% | 12.2% → 8.9% |

  Both groups shrink against the rest of the search, as expected. The split between the check counters and the other per-line counters is only weakly identified: the per-seed cost of `dirty_constraint_enqueue`, for example, ranges from 0 to 1.9e-8 s. The models' totals and rankings are what the held-out scores validate, not this split.
- **Tuned gates.** The sweep-1/2 winners in #107 were chosen under the old costs. They are kept as they are; later tuning runs will use the recalibrated model (#121).
- **Micro bench.** The controlled bench times `check_line_clues` (affine over line size) and `scan_cell` (one unplaced cell). The `dp_*` sections are unchanged.

## Summary

| Experiment | Runtime change per line | State reduction | Transition reduction | End-to-end change | Correctness | Decision |
|---|---|---|---|---|---|---|
| A: final-target check | −1 to −3% (≈0 with F1 + D) | 0–2% (infeasible only) | 0–3% backward | not run | identical | rejected |
| B1: skip zero-count sets | +4 to +6% | ~1% | ~1% | not run | identical | rejected |
| B2: live transitions only | +7 to +9% | ~1% | 3–8% forward, 4–5% backward | not run | identical | rejected |
| C: geometric bounds (+ B2) | −8 to +1%; −4 to −12% with F1 + D (worse than F1 + D alone) | 12–19% | 12–27% | not run | identical | rejected |
| D: side-mask table | −5 to −8% | 0 | 0 | with F1: −3 to −7% (kernel alone) | identical; table checked | **kept** |
| E: per-set geometric mask | no better than C | as C | as C | not run | identical | rejected |
| F1: branchless support | −13 to −19% | 0 | 0 | with D: −3 to −7% (kernel alone) | identical | **kept** |
| G: domain-aware bounds | not built (ceiling 5–12% of sets) | n/a | n/a | n/a | n/a | rejected |
| H1: branchless registration | worse than F1 + D | 0 | 0 | not run | identical | rejected |
| Clue check, single read | −39 to −56% per line check | n/a | n/a | a further 12–16 points; −14 to −22% in total | identical verdicts and counters | **kept** |

**Recommended implementation:** F1 + D + the single-read clue check, as committed on `claude/line-kernel-speedups`.
