# Solver speedups

_Experiment reports. The benchmark driver (`scratch/bench/`) is git-ignored and not in the repository._

Twenty-two rounds, newest first. How the solver works now is in [how-it-works.md](../how-it-works.md).

# Round 22: restarts after dead ends, and another rule for hard puzzles

**Question:** does the search get smaller if a restart comes after a number of dead ends instead of guesses, if the guesses follow another rule after it, and if that rule uses random numbers or priors?

**Result:** minimal puzzles of size 9 take 31% to 32% less time and 43% to 45% fewer guesses. Random puzzles take as long as before. **Puzzles of size 9 with one wrong value take 3% longer on average,** but the hard ones among them 22% to 25% less. The other rule brings most of it, and the dead ends help with wrong values. Random numbers do not help.

Times are against the solver of round 20, with `max_solutions=2`, in the normal build and with `x86-64-v3`. They are means over four code layouts, one process at a time in whole passes over a set.

| Set | Guesses before | After | Longest search | Time, normal / `x86-64-v3` |
|---|---|---|---|---|
| Random, size 7 | 9.44 | 9.44 | 30 → 30 | -0.3% / -0.1% |
| Random, size 8 | 15.74 | 15.73 | 122 → 77 | -0.2% / +0.5% |
| Random, size 9 | 24.50 | 24.43 | 147 → 163 | +0.1% / 0.0% |
| Minimal, size 7, seed 71 | 13.84 | 13.49 | 137 → 103 | 0.0% / -0.2% |
| Minimal, size 8, seed 81 | 36.89 | 30.93 | 620 → 352 | -6.3% / -5.2% |
| **Minimal, size 9, seed 92** | 121.2 | 67.1 | 4,271 → 702 | **-31.9% / -31.9%** |
| **Minimal, size 9, seed 201** | 117.5 | 66.7 | 5,778 → 1,314 | **-30.7% / -31.0%** |
| **Minimal, size 9, seed 202** | 119.0 | 67.2 | 5,781 → 764 | **-30.8% / -31.0%** |
| One wrong value, size 9 | 8.80 | 8.90 | **146 → 716** | **+3.2% / +2.6%** |
| One wrong value, hard and solvable | 107.3 | 68.5 | 1,891 → 927 | -24.8% / -24.9% |
| One wrong value, hard and impossible | 207.9 | 119.9 | 3,311 → 531 | -22.5% / -22.2% |

The random puzzles are 4,000 per size from the `benchmark` split, the minimal ones 3,000 per set from `minimal_puzzles`. The hard sets have 5,412 and 1,632 puzzles that take over 100 guesses without restarts, in other orientations than the one that chose them. So they show what happens to hard puzzles, not to the average one. The settings were chosen on other puzzles, only the kind of rule also with a look at the minimal puzzles of size 8.

## What changed

- **Dead ends.** The first attempt may have 16 guesses that lead to a contradiction at once, each further one four times as many as the last. Before, it was 40 guesses, twice as many in each further attempt, and more if the search had come back to a low level.
- **Another rule from then on.** After 16 dead ends, the solver looks at the two highest digits that are not placed everywhere and takes the one with the fewest places in a line. Tall digits and lines with many failures or low clues count, too ([how-it-works.md](../how-it-works.md#hard-puzzles)).
- `SEARCH_RESTART_DEAD_ENDS` replaces `SEARCH_RESTART_NODES` and `SEARCH_RESTART_LEVELS`.

## Why the new rule is not used from the start

On hard puzzles it would be even better from the first guess. But it needs more guesses on random ones:

| New rule | Minimal, size 9, seed 92 | Random, size 9 | Random, size 8 | Random, size 7 |
|---|---|---|---|---|
| Never (solver before) | 121.2 | 24.5 | 15.7 | 9.4 |
| From the first guess | 58.8 | **28.8** | **17.5** | **9.9** |
| After 1 dead end | 59.9 | 25.4 | 16.2 | 9.5 |
| After 4 | 61.6 | 24.6 | 15.7 | 9.4 |
| **After 16** | 67.2 | 24.4 | 15.7 | 9.4 |
| After 32 | 69.1 | 24.4 | 15.7 | 9.4 |

The two kinds of puzzles spend their guesses in different places. This is the search up to the first solution, without restarts:

| Set, size 9 | Rule | Right guesses on the way to the solution | Guesses in wrong branches | A guess on the way is right | Guesses per wrong branch |
|---|---|---|---|---|---|
| Random | old | **20.8** | 3.2 | 95% | 2.8 |
| Random | new | **25.2** | 3.0 | 97% | 3.4 |
| Minimal, seed 92 | old | 4.4 | **51.5** | 43% | 8.9 |
| Minimal, seed 92 | new | 5.1 | **27.9** | 54% | 6.5 |

- **Random puzzles** have many solutions, so nearly every guess is right. What counts is how much each one settles. A digit that has only two places left in its line tells little when it is placed, so the new rule needs four more guesses to fill the grid.
- **Minimal puzzles** have one solution. Nine in ten guesses are in wrong branches. A digit with two places is right half of the time, and a wrong one fails sooner.

So the dead ends do not make the new rule better. They tell which kind of puzzle it is: only about 1% of the random ones get to 16.

## What each part does

Estimated from the guesses, checks and cells, not measured. The errors are one standard error.

| Version | Minimal, size 9, seeds 201 and 202 | Hard, solvable | Hard, impossible |
|---|---|---|---|
| Dead ends, old rule | +0.9% ± 1.1 | -10.8% ± 1.3 | -1.9% ± 1.1 |
| New rule after 16 dead ends, no restarts | -39.5% ± 1.8 | -1.3% ± 2.4 | -12.9% ± 4.1 |
| New rule after the first restart, old restarts | -19.1% ± 1.6 | -19.6% ± 1.2 | -21.3% ± 1.9 |
| New rule after 16 dead ends, old restarts | -39.2% ± 1.8 | -30.9% ± 1.4 | -31.4% ± 2.1 |
| **Both** | -38.6% ± 1.8 | -37.2% ± 1.4 | -33.4% ± 2.1 |
| Both, random numbers in the line scores | -37.6% ± 1.8 | -35.8% ± 1.3 | -31.1% ± 2.1 |
| Both, random numbers for the cells | -38.6% ± 1.8 | -37.6% ± 1.4 | -33.4% ± 2.1 |
| Both, priors for the cells | -38.8% ± 1.8 | -41.7% ± 1.4 | -32.4% ± 2.0 |

- **Random numbers** were new after each restart. The failures of the lines already change the guesses enough.
- **Priors** say how often a digit is at a place for the two clues of a line. They may help solvable puzzles with a wrong value a bit. Their cost was not measured.
- **Only the highest digit** is not enough: impossible puzzles then needed 76% more guesses on one set.

## What it means for the bank and the work model

- Hard puzzles take less work now. The levels of puzzle bank v3 grade the work of the solver that rated it, so this one needs less for its hard levels than they say. The bank stays valid, but new ratings cannot be compared with its hard levels.
- The work model does not know the costs of the new rule. It should be calibrated again before the next tuning.

# Round 21: missing clues in the line score

**Question:** the branching rule prefers lines with low clues. A missing clue is stored as 0, so a line that misses one gets a bonus it has not earned. Does the search get better if a missing clue counts as an average one (3, version A) or as the size of the puzzle (version B)?

**Result:** no. Neither version clearly saves guesses, and random puzzles get up to 2% slower. The solver is unchanged.

The random puzzles are samples of 4,000 from the tuning data, where 5% of the clues are missing. The minimal ones are 3,000 per set from `minimal_puzzles` with this seed, where more than half are. `max_solutions=2`. The errors are one standard error over the puzzles. Times are means over four code layouts in the normal build and with `x86-64-v3`, one process at a time in whole passes over a set.

| Set | Guesses | A | B | Time, A | Time, B |
|---|---|---|---|---|---|
| Random, size 7, `benchmark` | 9.44 | +0.3% ± 0.3 | +0.2% ± 0.3 | +0.7% / +1.7% | +0.6% / +1.2% |
| Random, size 8, `benchmark` | 15.74 | +0.5% ± 0.3 | +0.4% ± 0.4 | +0.7% / +1.0% | +0.8% / +1.8% |
| Random, size 9, `benchmark` | 24.50 | +0.6% ± 0.4 | +0.7% ± 0.4 | +0.5% / +0.7% | +1.4% / +1.2% |
| Minimal, size 7, seed 71 | 13.84 | -0.9% ± 0.4 | -0.8% ± 0.6 | -0.6% / +0.6% | +0.2% / -0.9% |
| Minimal, size 8, seed 81 | 36.89 | -1.4% ± 0.8 | -1.6% ± 0.9 | -0.4% / -0.9% | -0.6% / -0.8% |
| **Minimal, size 9, seed 92** | 121.2 | -1.3% ± 1.8 | -2.6% ± 2.6 | -1.4% / -2.3% | -2.7% / -2.0% |
| Minimal, size 9, seed 91 (used to choose) | 127.3 | -4.2% ± 3.2 | -1.0% ± 3.2 | -4.6% / -7.1% | -1.0% / -3.8% |

- **A few very hard puzzles decide the mean at size 9.** Over all eight rotations and reflections of each puzzle, A saves 2.5% ± 1.5 with seed 91 and nothing (+0.4% ± 1.1) with seed 92.
- **The bonus is not what makes minimal puzzles hard.** A prototype that uses another branching rule when 40% of the clues are missing, or after a restart, needs 75 guesses instead of 121 with seed 92.

# Round 20: the same search with more vectors

**Question:** how much faster is the solver if it does the same search with vectors of 16 or 32 bytes?

**Result:** size 9 takes 3.6% less time in the normal build and 7.4% less with `x86-64-v3`, compared with the solver before this round built the same way. **Sizes 5 to 8 take 3% to 5% more time in the normal build,** and 1% to 5% more with `x86-64-v3`. The guesses and the clue checks are exactly the same.

"Before" is the solver that skips implied clues and hidden cells ([how-it-works.md](../how-it-works.md#checking-a-clue)) and is compiled with `-funroll-loops`. "Commit `8521471`" is the one without these. Each time is the mean over the puzzles, each puzzle's fastest of two, in several processes per version in random order. Repeats differ by about half a point.

| Puzzles | Normal build, against before | Against `8521471` | `x86-64-v3`, against before | Against `8521471` |
|---|---|---|---|---|
| Size 5 | +4.8% | -5.0% | +4.7% | -2.6% |
| Size 6 | +3.6% | -3.7% | +2.4% | -2.6% |
| Size 7 | +3.2% | -4.3% | +1.3% | -4.6% |
| Size 8 | +3.1% | -2.1% | +1.1% | -2.7% |
| **Size 9, validation** | **-3.6%** | **-9.0%** | **-7.4%** | **-10.3%** |
| **Size 9, fresh puzzles** | **-3.6%** | **-9.1%** | **-7.4%** | **-10.5%** |
| Size 9, 2,000 other puzzles | -3.6% | -9.2% | -7.7% | -10.5% |
| Size 9 with a changed clue | -4.7% | -10.1% | -7.7% | -11.3% |

## What changed

The gains of single parts were measured at size 9 before the hidden cells were skipped, when all of them together saved 7.7% in the normal build and 8.3% with `x86-64-v3`.

- **Singles in all views at once.** The four words of a layer lie next to each other, so that one vector holds them, and a placement changes them together.
- **Removing a line's lost digits** from all layers with vectors. This and the singles were not timed apart. Together they were about half of the gain in the normal build and nearly all with `x86-64-v3`.
- **Storing a solution** as a whole grid instead of digit by digit: 2% in the normal build, nothing with `x86-64-v3`. At size 6 it was 6% there.
- **Checking the givens** only where there are any: 1.6% in the normal build, nothing measurable with `x86-64-v3`. Most puzzles of size 9 have four, but all 81 cells were looked at.

**WebAssembly uses `-msimd128` now** and is about 10% faster at size 9. Without this flag the new code was 5% slower than before. That was measured with the vector types of the compiler; now such a build uses plain C.

## Without vectors

The code with vectors is in its own directory, `src/c/core/vector/`, and every function there also has a version in plain C. Moving the code there did not change the time. **Plain C is slower than the solver before this round,** as the new layout of the layers is made for vectors:

| Puzzles | Normal build, plain C against before | `x86-64-v3`, plain C against before |
|---|---|---|
| Size 5 | +19% | +19% |
| Size 6 | +15% | +16% |
| Size 9, validation | +5% | +4% |

Nearly all of this is the search for singles. Only targets without vectors use plain C. ARM processors use the vectors of the compiler; the results were checked there in an emulator, but the time was not measured.

## Things to know

- **The tables of a size take longer to fill:** 3 µs at size 5 to 11 µs at size 9, instead of 1 to 6 µs. This happens when the size of the puzzles changes. A workspace has 84 KB instead of 68 KB.
- **Small changes of the code move the time by up to 5%** without changing what it does, as the compiler lays it out differently. So each step was timed.
- **Rounds 18 and 19 timed versions in one process,** where the place in memory can favour one by 2% to 4%. Their small differences are less certain than they look.

## Also tried

- Clue checks of several lines in one vector, a loop over the sides that are due only, and placing the singles of all words after one search: slower.
- Moving the side along in the clue check instead of shifting by a variable: no gain.
- Leaving out `-funroll-loops`: 1% to 2% slower in the normal build and 1% with `x86-64-v3`. About 15 other flags and profile-guided optimization did not help both builds.

# Round 19: 20% fewer guesses at size 9

**Question:** is there a branching rule that saves 20% of the guesses and 10% of the time at size 9? Smaller sizes may get a little slower.

**Result:** the guesses yes, the time no. The best rule saves 19% to 20% of the guesses, but is 3% to 5% slower than the current one when both are built with the same flags. The solver is unchanged.

Measured as in round 18, on 10,000 validation puzzles of size 9. The last table also uses 10,000 fresh puzzles that no earlier run had seen. Every version found the same number of solutions, counted up to two, on every puzzle.

## One digit is enough

Always guess the **tallest digit that is not placed everywhere yet**, and compare its places in the whole grid. That saves as many guesses as scoring every candidate, with about 15 places per guess. Terms of the score, for both lines of a place:

| Terms | Guesses | Clue checks |
|---|---|---|
| Failures, places left, distance to the open clue, prior of the clue pair | -17% to -19% | +5% to +6% |
| The same, places that would be left with one digit, best prior in each line | -19% to -20% | +2% to +3% |
| The same, with the sum of the priors in each line | -20% | -1% to +1% |

The priors are tables computed beforehand, one per clue pair. Adding them up per digit when a puzzle starts costs about 130 ns.

## Time

**If choosing were free**, with choices recorded and played back as in round 18. Repeats differ by up to 2%, as the code is laid out differently:

| Rule | Guesses | Time |
|---|---|---|
| The current rule | 0% | -8% |
| One digit, 17 terms | -20% | -12% |
| All candidates | -21% | -14% |

So 20% fewer guesses are worth 4% to 6% of the time, which the choice and its tables then use up. Checks of clues stay the same, and they are most of the time.

**With the real cost of choosing:**

| Version | Guesses | Time against the current build | Against the current rule with the same flags |
|---|---|---|---|
| Four terms, plain C | -19% | +14% | +14% |
| Four terms, SSE2 bytes | -18% | +2% | +2% |
| Current rule, `x86-64-v3` | 0% | -6% | 0% |
| Current rule, `x86-64-v3`, hardware popcount | 0% | **-8%** | 0% |
| Four terms, AVX2, hardware popcount | -18% | -6% to -7% | +1% to +3% |
| Six terms, AVX2, hardware popcount | **-19% to -20%** | -4% to -5% | **+3% to +5%** |

- **All of the gain in the last two rows comes from the compiler flags,** not from the rule.
- The current rule takes about 45 ns per choice in the normal build, and about 20 ns with `x86-64-v3` and popcount. A better rule has even less to win there.
- With most versions the slowest puzzles got slower: up to 2.8 ms instead of up to 0.5 ms.

## Also tried

- **One ranking for several guesses:** up to four guesses from one list save 20% of the guesses, but by the cost model take 3% more time than ranking again, before the cost of the list.
- **Priors that know the buildings already placed** did not beat the priors of the clue pair.
- **Two guesses at once, checked together:** 41% of the pairs fail, and guesses rise by 13%.
- **Other waiting times for clue checks,** tuned together with the rule: no gain.

## Left open

- `bit_count` avoids the builtin, which is a slow call on plain x86-64. With `x86-64-v3` it is one instruction, and using it there saves 2% with identical results.
- The small score of both lines from round 18 still saves about 3% at size 9 in the normal build, but nothing with `x86-64-v3`.

# Round 18: scoring both lines of a guess

**Question:** the branching rule picks a line first and uses the other line of a cell only for ties. Can a score of the whole candidate halve the guesses, and does that save time?

**Result:** no. Half the guesses is about what a rule gets that knows which guesses are right. A realistic score over all candidates saves up to 30%, but the solver does not get faster, even if the score costs nothing. A small score of both lines saves 2% to 3% of the time at size 9 and about 1% at size 8, but costs 2% to 3% at sizes 5 and 6. The solver is unchanged.

Times are against the current solver, as shifted geometric means over validation puzzles with `max_solutions=2`, each puzzle's fastest of 6 or 7 alternating runs. Repeats differ by up to 1%. Weights were tuned with CMA-ES on training puzzles.

## The limit

These rules only guess what can still be completed, found by a full search, and of that the guess that fills the most cells. **Choices are recorded and played back, so choosing costs nothing** (1,000 puzzles per size):

| Free choices | Guesses, size 7 | 8 | 9 | Time, size 7 | 8 | 9 |
|---|---|---|---|---|---|---|
| The current rule | 0% | 0% | 0% | -2% | -8% | -11% |
| A perfect place for the current digit and line | -31% | -38% | -41% | -7% | -13% | -16% |
| A perfect place for the current digit in the whole grid | -40% | -50% | -54% | -9% | -16% | -20% |

So perfect guesses would save 9% of the time at size 9, on top of the 11% for not having to choose.

**Why guesses say little about the time:** a regression over the puzzles of size 9 gives about 90 ns per guess, 30 ns per clue check and 9 ns per checked cell. Guesses are 20% of the time, checks 68%. A guess that fills more cells needs as many checks.

## Scores over all candidates

A linear score of 33 to 38 features for every candidate of the grid: digits left, places left and open clues in both lines, failures, taller buildings, neighbours left with one or two options, and how likely the clues make the digit there.

| Tuned for | Guesses, size 7 | 8 | 9 | Time if the score were free, size 7 | 8 | 9 |
|---|---|---|---|---|---|---|
| The current rule | 0% | 0% | 0% | -3% | -7% | -10% |
| Guesses only | -22% | -27% | -29% | +3% | +5% | +3% |
| Guesses and time | -19% | -23% | -26% | -5% | -6% | -10% |
| Time only | -11% | -11% | -10% | -5% | -9% | -14% |

Bolder guesses fill more cells but fail more often, and each failure costs checks. Guesses that fill the most cells without regard to failures need over 30 times as many at size 9.

## What a cheap score can do

Keep the line and its tallest building, and score the places for it by both lines:

    line score of the other line
    + prior_weight × (log2 of the priors in both lines)
    − digit_weight × (digits left) − pair_weight × (1 if two digits are left)
    − distance_weight × (steps to the clue that is open)

The **prior** is how often a building of this height stands at this place, over all permutations that meet the line's two clues, relative to an even spread. It only depends on the clues, so it is a table per size. Weights, in open cells: 1.22, 1.26, 6.97 and 0.50, with 0.125 for failures and 0.043 for clues.

| With the cost of the score | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|
| Guesses | -2% | -7% | -6% | -4% | -1% |
| Time | +2% | +2% to +3% | 0% | -1% | -2% to -3% |

- **The other line matters.** Both priors got the same weight when tuned apart.
- **Two digits left are bad,** unlike in the current rule, once the prior says what is likely.
- The number of solutions was the same on every puzzle. Size 9 puzzles with one wrong clue take as long as before on average, but the slowest took 1.1 ms instead of 0.25 ms.
- **More terms** gain nothing: places left in the other line, its distance to the clue.
- **The best two lines** instead of one: another 1% by prediction, but +7% to +9% in time.
- **Choosing takes 10% of the time at size 9 as the search waits for it,** not for its work: scoring all lines or all places twice costs 1% at most. Scoring the places without jumps, for the current rule or the new one, takes 4% to 7% longer.

# Round 17: compiler effort, predicting misses, and learned combinations

**Questions:** can compilers do more on their own, with profiles or more effort? Can checks and guesses that achieve nothing be predicted? Can the search learn more combinations of guesses that fail?

**Result:** no speedup. Only 22 of the 45 forced inlinings are needed, so the others are gone. The search stays as it is.

## Compiler effort

Time against the build as it is, GCC 13. The profiles come from the training puzzles, the times from the validation puzzles:

| Build | Size 5 | Size 7 | Size 8 | Size 9 |
|---|---|---|---|---|
| With a profile (PGO) | 0% | +2% | 0% | +1% to +2% |
| No forced inlining | +3% | +3% | 0% | +4% |
| The same, with a profile | +4% | +2% | +3% | +6% |
| The same, with much higher inlining limits | +2% | +2% | 0% | +4% |
| Pointer analysis across functions, one link partition, more register allocation effort | +1% | -1% | 0% | -1% |
| Clang 18, forced inlining | | | | +3% |

The standard errors are 0.3% to 1.7%, so the last GCC row is noise. Neither a profile nor higher limits replace the forced inlining. It matters in `singles.c`, `clue_check.h`, `placement.h`, `layer_rows.h` and `line_check.c`. The attribute made no measurable difference elsewhere, so those functions are plain `static inline` now.

## Predicting checks that achieve nothing

11% (size 7), 17% (size 8) and 20% (size 9) of the clue checks neither settle the clue nor rule out anything nor find a contradiction. Boosted decision trees predict them well (AUC 0.91 at size 9), but only for a few checks: of the 5% they are most sure of, 84% achieve nothing, of the first 20% only 65%. A skipped check that would have found something costs guesses.

They are mostly checks of high clues in lines with many open cells. Rules that let these wait, too:

| A check also waits if | Checks, size 9 | Guesses, size 9 | Time, size 8 | Time, size 9 |
|---|---|---|---|---|
| clue of 4 or more, up to two buildings placed, more than 4 cells | -4% | +3% | 0% | 0% |
| clue of 5 or more, the same | -1% | +1% | +1% | 0% |
| clue + open cells at least the size + 3 | +3% | +4% | +1% | +3% |
| clue + open cells at least the size + 2 | +28% | +29% | +11% | +20% |

**Guesses** have even less room: 6% of them fail at once at size 9, and 20 of 23 lead straight to the solution.

## Learned combinations

When a guess fails, often only a few of the guesses before it are to blame. A combination of them can be avoided in the rest of the search. Guesses on hard puzzles of size 9, first without the cost of learning:

| Learned | Hard solvable | Impossible |
|---|---|---|
| Up to 2 guesses to blame, found by leaving out one at a time | -6% | -29% |
| Up to 4 | -9% | -34% |
| Every failure explained as in a SAT solver, from the reason of each removal (first 600 puzzles) | -7% | -19% |
| **With the cost:** up to 2, by halving, only after 200 guesses | +7% | +17% |
| **With the cost:** trying a failed guess again further up the path | +5% | +1% |
| What each probe of the lookahead ruled out, used in both directions | -1% | -2% |
| All earlier paths instead of the last | 0% | -1% |
| A lookahead after the first guess as well | 0% | 0% |

- **There is something to learn,** but finding out which guesses are to blame takes several propagations per failure, more than it saves.
- **Explanations** need one replay of the path per failure, and tracking the reasons in the normal search would slow down every puzzle.
- **What costs nothing extra** knows little that propagation does not find anyway. Its 2% come before the cost of looking it up at every node.
- Normal puzzles gain less than 1% in every case.

# Round 16: one loop for all searches

**Question:** can the kinds of search share one general form, with fewer functions, so that compilers produce better code? Does size 9 get faster?

**Result:** yes. The search makes exactly the same guesses and checks, in 3% to 4% less time at size 9 and 1% to 2% less at the other sizes.

## The loop

Guesses, the way back, the lookahead of a restart and the kept path each had their own code that changed a node and propagated it. Now every step only changes a node or moves to another one, and `tree_search` propagates in one place. The lookahead (`src/c/core/lookahead.h`) differs from the search in two points only: how the next candidate is chosen, and that a node that is still open after the propagation leads back to the root.

As `propagate` has one caller now, compilers merge the loop, the propagation, the search for singles and the choice into one function of 10 KB. Only the clue checks stay a call.

| Tried on top or instead, size 9 | Time |
|---|---|
| **One loop with one propagation** | -2% |
| The old search with everything inlined into it (146 KB of code) | +1.4% |
| Clue checks inlined into the loop, too | +0.5% |
| A copy of the solver with 9 as a constant size | +0.7% |
| The four words of a layer side by side, to search all views for singles at once | +14%: wide reads wait for the narrow writes just before them |
| The node copied word by word, or by a string instruction | +3%, +1% |

## Presolve

- **The root layers of size 9** take about 850 cycles instead of 1,100. The digits of a cell are spread to a bit per byte once instead of twice, which the compiler did not find on its own, and squares and borders are built in arrays of their own.
- **The givens** are checked in one pass over the cells instead of one per line. This gives the same answer on 1,800,000 random grids.

`nodes` is now 1 instead of 0 if the clues already contradict each other at the root, as the interface describes it: the guesses, and the root.

The times are for the flags of the real build. The benchmark used to export all functions, which hid the effect of merging them.

# Round 15: checks in place, and a stronger lookahead

**Questions:** a clue check is a small tree search of its own, with states merged. Can it change the node in place, to save moving state back and forth? And can the restarts of round 14 be refined?

**Result:** the moves cost less than they seem to, but writing the result back got faster: 2% to 4% less time for sizes 7 and 8 and about 1% for size 9. Hard impossible puzzles need 14% fewer guesses on average, and hard solvable ones about as many as before.

## What moving state costs

Each step was done twice, which shows its cost as extra time:

| Step | Size 7 | Size 8 | Size 9 |
|---|---|---|---|
| Copy the node for a guess (362 bytes) | 1.1% | 1.5% | 2.2% |
| Lift the line out of the node for a check | 5.0% | 4.2% | 3.8% |
| Write what a check ruled out back to the node | 6.0% | 6.2% | 6.9% |

- **The node copy** is the most that changes in place with an undo list could save, and keeping the list costs time as well. Not tried.
- **The line** already is a word of the node, and the check runs on it directly. What is left is masking outdated candidates and splitting it at the tallest building.
- **Writing back** went candidate by candidate, 2.6 per check that rules out something, with table lookups for each view. The spots of a line's layer are in the same bit of every layer of the other line view, so all of them can go at once without a branch (`src/c/core/line_removal.h`). Lines on the border of size 9 keep the old way.

## A stronger lookahead

A restart probes the digits of root cells and dropped only those that fail. If all other digits of a cell rule out a candidate, that is gone too, whichever digit is right (necessary assignments). The probes have computed this already, and the kept path needs the same removal, so they share the code (`src/c/core/candidate_rows.h`).

| Test half, final settings | Mean guesses, solvable | over 1,000 | over 5,000 | largest | Mean guesses, impossible | over 1,000 | over 5,000 | largest |
|---|---|---|---|---|---|---|---|---|
| Round 14 | 108 | 25 | 0 | 4,065 | 295 | 65 | 18 | 12,191 |
| Now | 107 | 30 | 0 | 4,731 | 253 | 43 | 6 | 12,564 |

In time (geometric mean) that is 5% less for solvable and 6% less for impossible ones.

- **Cells to probe:** up to 2, 4, 6 digits at the first, second, third restart. One digit more each time leaves impossible puzzles 10% larger; 2, 4, 8 digits sends more solvable ones over 1,000 guesses.
- **Repeating the probes** until nothing changes gains nothing.
- **`SEARCH_RESTART_LEVELS` is 2 now** instead of 3, which needs 3% fewer guesses for solvable puzzles and as many for impossible ones. Without the levels the rule would be simpler, but impossible puzzles would need 12% more guesses on average.

# Round 14: remembering the path, restart values, and a faster presolve

**Questions:** are refuted combinations of guesses (nogoods) worth their code? Do better restart values exist, if normal puzzles may lose up to 15%? Can a lookup table speed up the presolve, which turns the clues into the first candidates?

**Result:** yes to all three, and normal puzzles lose nothing. Hard impossible puzzles need 19% fewer guesses on average and hard solvable ones 13% fewer. Sizes 5 to 8 take 3% to 7% less time; size 9 stays within 1%.

| Test half (as in round 13) | Mean guesses, solvable | over 1,000 | over 5,000 | largest | Mean guesses, impossible | over 1,000 | over 5,000 | largest |
|---|---|---|---|---|---|---|---|---|
| Round 13 | 125 | 32 | 3 | 9,965 | 364 | 81 | 21 | 27,331 |
| Now | 108 | 25 | 0 | 4,065 | 295 | 65 | 18 | 12,191 |

The shifted geometric mean of the guesses falls by 8.4% ± 0.9 and 2.0% ± 1.1. In time, the solvable ones gain about 6%. The impossible ones take as long as before on average (geometric), but the slowest takes 7 ms instead of 12.

## Keeping the last path

Round 13 tried nogoods as lists of guesses and called the 5% to 10% too expensive in code. There is a simpler form (`src/c/core/kept_path.h`, about 85 lines): a restart copies the path it gives up, that is its guesses and the nodes below them. A candidate missing in such a node cannot hold together with the guesses above it. When the search has the first guesses of that path placed again, it takes over what is missing. This covers the refuted guesses and everything that followed from them.

| Kept, with 40 guesses and 3 levels | Mean guesses, solvable | Mean guesses, impossible |
|---|---|---|
| Nothing | 119.6 | 332 |
| **The last path** | 108.4 | 289 |
| The last four paths | 107.3 | 287 |

These are prototypes; the final code differs by a few guesses. One path is enough. Before the first restart there is none, so normal puzzles only pay for one test per guess.

## Restart values

Guesses on the tuning half against 40 guesses and 4 levels without a kept path. The rows below keep the last path and have 3 levels:

| `SEARCH_RESTART_NODES` | Normal size 9 | Normal size 8 | Hard solvable | Hard impossible |
|---|---|---|---|---|
| 25 | +22.5% | +1.2% | -6.2% | -1.9% |
| 30 | +8.3% | +0.1% | -6.1% | -1.6% |
| 35 | +1.5% | 0.0% | -6.0% | -2.0% |
| **40** | 0.0% | 0.0% | -3.5% | -1.8% |
| 50 | -0.1% | 0.0% | -0.4% | -1.1% |
| 60 | 0.0% | 0.0% | +2.3% | -0.3% |

So the lower end is not an edge but a slope, and below 35 there is nothing to buy with it. Fewer levels favour solvable puzzles: 2 instead of 3 gives another 4% there, but impossible ones lose 2%. A growth of the limit by 1.5 or 3 instead of 2, and a lookahead that starts with cells of one digit more or less, only trade one kind of hard puzzle for the other.

## Presolve

The presolve already was a lookup table: `clue_digits` has the digits each cell of an empty line keeps, for each of the (size + 1)² pairs of clues. A comparison with an exact calculation for all pairs of sizes 5 to 9 found no difference, so better entries do not exist. What took time was turning them into the bit planes of the three views. Each cell now goes into the column and the row view in one step, and the digit view is copied from the rows (`src/c/core/root_layers.c`).

| Cycles | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|
| Before | 625 | 791 | 1,065 | 1,104 | 1,265 |
| Now | 327 | 389 | 521 | 470 | 1,200 |

Size 9 gains little, as its ninth row, column and digit do not fit the same words. A table of ready bit planes per line was no faster for sizes 5 to 8 (size 9 was not tried).

# Round 13: smarter restarts

_Round 14 changed the values and added what the last path has ruled out. "Trying" candidates at the root is a lookahead in the terms of SAT solvers: it probes for failed literals._

**Question:** round 12 restarts large searches at fixed sizes and only keeps the failures of the lines. Can a restart use more of what the search learned, and can the search itself tell when a restart is worth it?

**Result:** yes to both. At a restart the root now tries candidates one by one and drops those that lead to a contradiction at once. The limit of an attempt depends on how far the search has come back up. Hard impossible puzzles need 58% fewer guesses on average, and hard solvable ones 14% fewer. Normal puzzles take the same time.

## How it was measured

The slowest puzzles of a set are too few and too random to compare variants. So 3,000,000 puzzles with one wrong value were made from the training and validation puzzles. Those with over 100 guesses without restarts were kept, and replaced by 3 or 7 of their mirrored and rotated versions, so that the choice of the puzzles favours no variant. One half was used to choose, the other only for the tables below: 1,393 solvable puzzles (4,179 versions) and 335 impossible ones (2,345 versions), all of size 9. Searches are cut off at 50,000 guesses, which hides part of the gain.

| Test half | Mean guesses, solvable | over 1,000 | over 5,000 | Mean guesses, impossible | over 1,000 | over 5,000 |
|---|---|---|---|---|---|---|
| Round 12 | 146 | 36 | 3 | 867 | 122 | 51 |
| Now | 125 | 32 | 3 | 364 | 81 | 21 |

The shifted geometric mean of the guesses falls by 7.4% ± 0.7 and 6.5% ± 2.7. The slowest impossible one takes 13 ms, against 240 ms with round 12 and 140 ms without restarts. **Round 12 made impossible puzzles slower:** a proof has to cover the whole tree, so what an attempt has done is lost.

## What to learn from an attempt

Guesses on the tuning half, with the restart rule of round 12 or a similar one:

| Kept or added at a restart | Effect |
|---|---|
| Failures of the lines (kept since round 12) | essential for solvable puzzles: without them the mean is more than twice as high. No effect on impossible ones |
| **Try candidates at the root, drop those that fail at once** | impossible: mean halved. Solvable: no effect |
| Remember refuted combinations of guesses (nogoods) | mean 5% to 10% lower, for much more code |
| Weigh recent failures more | none, or worse |
| Count failures per candidate, not only per line | none |
| Guess in the line that failed last | much worse |
| Random changes to the scores | none |
| Try candidates below the root, too | worse with every level |

**Which candidates to try** matters most. Cells with two digits are cheap to try but leave some very large searches. Trying all candidates removes most of those, but costs every solvable puzzle about 100 guesses. So the first restart tries the cells with two digits, the second those with up to three, and so on. That costs little, as each attempt is also twice as long as the last.

## When to restart

The best measure is how much of the tree is done: each guess takes a share of what is left at its level, and guesses so far divided by the share that is done estimate the size of the whole tree. A search that is nearly done then goes on, and one that is stuck stops early. Computing this at every node is not needed. The lowest depth the search has come back to works as well: everything below it is settled.

An attempt may take `SEARCH_RESTART_NODES` (60) guesses, and twice as many for each of the lowest `SEARCH_RESTART_LEVELS` (4) levels it has come back to, so 960 once it is back at the root. Every attempt may take twice as many as the last. The guesses that try candidates at the root do not count towards the limit, but are part of the reported `nodes`.

- **The first limit has a sharp lower end.** With 25 guesses the hard puzzles improve even more, but normal size 9 puzzles, which need 24 guesses on average, get 30% larger. From 50 on they do not change.
- **Limits that grow slower are worse:** by half, by a fifth, or in the Luby sequence, which is common in SAT solvers.

## Normal puzzles

| Size 9 | 99.9th percentile of the guesses before | after |
|---|---|---|
| 45,000 training puzzles | 132 | 113 |

Solving takes 0.1% to 0.3% more instructions, and the change in time is within the error of up to 0.9%. The steps of the search are inlined for that, and the full test for a restart runs only from 60 guesses on.

# Round 12: restarts, and exact checks once more

_Round 13 replaced the restart rule below, and found that it made impossible puzzles slower on average._

**Result:** a search that gets large starts again at the root and keeps what the lines learned. The largest searches of solvable size 9 puzzles shrink by about a factor of ten, and normal puzzles take the same time. Exact line checks cost far more than they save at every place in the search, the root included.

## Restarts

One early wrong guess can make a search huge, as everything below it is searched before the guess is taken back. While no solution is known, the search now starts again at the root when it reaches `SEARCH_RESTART_NODES` (400) guesses, then 800, 1,600 and so on. The lines keep their failures, so the next attempt starts with the lines that caused trouble. First choices that were searched completely stay removed.

Guesses, size 9, `max_solutions=2`:

| Puzzles | Mean before | after | 99.99th percentile before | after | Largest before | after |
|---|---|---|---|---|---|---|
| 45,000 training | 24.9 | 24.5 | 505 | 439 | 14,801 | 606 |
| 15,000 validation | 24.7 | 24.4 | 1,134 | 417 | 4,630 | 439 |
| 90,000 mirrored | 24.6 | 24.5 | 578 | 417 | 4,978 | 763 |
| 60,000 with one wrong value | 12.5 | 12.4 | 1,134 | 453 | 3,555 | 2,423 |
| 4,000 corrupted, first set | 20.9 | 8.3 | | | 51,740 | 1,117 |
| 4,000 corrupted, second set | 8.1 | 8.5 | | | 924 | 2,748 |
| 4,000 corrupted, third set | 8.1 | 8.1 | | | 488 | 517 |

The 99.9th percentile does not change. The slowest training puzzle takes 0.4 ms instead of 4.5 ms, and the slowest corrupted one of the first set 0.7 ms instead of 25 ms. Sizes 7 and 8 rarely reach 400 guesses. The change of the shifted geometric mean of the time is within the error of 0.5% at sizes 7 to 9.

- **The limit hardly matters for solvable puzzles.** With 50 to 400 the largest search always stayed below 1,000 guesses.
- **Impossible puzzles stay a lottery.** Which one is the slowest changes with every setting, and a restart can also make one slower, as in the second corrupted set. 400 had the smallest largest search over all sets, but that is partly chance.
- **Not after the first solution.** Searching all solutions would otherwise find many of them again: up to three times the guesses at size 6.

## Exact checks

The clue check is approximate. How much would an exact one save, where, and can that be predicted? An exact dynamic program over the taken cells, compared with brute force on random lines, ran at every node on every changed line, until nothing changed:

| Exact checks | Guesses, size 8 | Guesses, size 9 |
|---|---|---|
| At every node (the most there is to gain) | −7.3% | −6.7% |
| Only at the root | −3.5% | −2.3% |
| Down to depth 3 | −5.6% | −3.8% |
| Only lines with up to 4 open cells | −1.4% | −0.9% |
| Only lines with an open clue | −7.0% | −6.3% |
| Only lines with two open clues | −2.4% | −2.1% |
| Root, tallest building placed, an open clue | −1.6% | −1.0% |

- **The root is the best single place:** 14% to 20% of the checks and 34% to 45% of those that remove something.
- **It can be predicted partly.** 25% to 31% of the checks with two open clues remove something, 13% to 16% with one and below 1% with none. Lines with up to 3 open cells have almost nothing to gain. Contradictions are found in 1 of 10,000 checks.
- **A hit is worth too little.** 7% of the guesses are 0.5 to 0.8 µs per puzzle, spread over 15 to 21 hits. So a hit saves about 35 ns, and a check that never misses would have to be faster than that.

The fastest exact check we found keeps all sets of taken cells as the bits of a word, one word per number of visible buildings for up to 6 open cells. Placing a building in a cell is then a mask and a shift for all sets at once. It takes 0.5 to 0.9 µs with one clue and 3 to 6 open cells, up to 4 µs with 8, and more with two clues. The approximate check takes about 20 ns.

| Exact checks in the solver, once at the root | Guesses, size 8 / 9 | Time, size 8 / 9 |
|---|---|---|
| Lines with an open clue | −1.4% / −0.8% | +201% / +318% |
| Lines with two open clues | −0.4% / −0.2% | +77% / +147% |
| Lines with an open clue and up to 6 open cells | −0.8% / −0.3% | +77% / +18% |

**In large searches only,** exact checks after the first 100 or 200 guesses keep the search small as well: at most 307 guesses in the corrupted sets. But each guess then costs so much more that the slowest puzzles take longer than with restarts alone in all three sets tried, and both together are no better.

# Round 11: remembering the results of clue checks

**Question:** does the search reach the same line domains on different paths, and is there potential in caching the results of clue checks, above all the expensive ones?

**Answer:** the same inputs do come back, but rarely in normal puzzles, and a check is about as cheap as a lookup. Every cache was slower or made no difference, so the solver is unchanged.

## How much repeats

Every check of 4,000 puzzles per set, with an unlimited cache that starts empty for each puzzle:

| Puzzles | Checks per puzzle | Same input seen before in this solve | Weighted by cost |
|---|---|---|---|
| Validation, size 7 | 44 | 5% | 4% |
| Validation, size 8 | 65 | 5% | 5% |
| Validation, size 9 | 90 | 7% | 6% |
| Corrupted, size 9 | 120 | 54% | 52% |
| Largest search in 4,000 training puzzles, size 9 (14,800 nodes) | 34,376 | 79% | |

The input is the candidates of a side and its clue, with mirrored sides counted as equal. Nearly all repeats are in the same line. Cost is estimated from the cells.

- **The expensive checks repeat least:** at size 9, 14% of the sides with 2 cells, 4% of those with 8.
- **Across puzzles more repeats.** A table that stays warm finds 22% of the checks at size 9 with 4,096 entries and 51% with a million, which is 24 MB and far outside the fast caches.
- **Whole subproblems hardly ever repeat.** Two nodes leave the same puzzle if the candidates of the open cells, the open clues and the filled cells of their lines agree. That happened at 2 of 185,000 nodes of the validation puzzles. Remembering these nodes would save 0.6% of the nodes on training puzzles and 0.2% on corrupted ones, all in one very large search each. The two children of a guess never share a solution, so equal states need lines that no longer matter.

## Timed

Tables with one entry per slot, kept between puzzles, against no cache. The search is identical. Errors are about 1%:

| Cache | Size 7 | Size 8 | Size 9 |
|---|---|---|---|
| 256 entries | +8% | +7% | +8% |
| 4,096 entries | +9% | +9% | +9% |
| 65,536 entries | +27% | +37% | +28% |
| 4,096 entries, only sides with 5 cells or more | +6% | +7% | +9% |
| 4,096 entries, only after 100 nodes | −1% | 0% | +1% |

The benchmark solves the same puzzles several times and keeps the fastest run, which favours a cache. Even so, the largest search above only gets 1% faster with a cache that starts after 100 nodes, although 79% of its checks repeat, and the 33 largest searches together do not get faster.

**Why:** a check takes about 63 cycles, some 20 ns. All checks of a size 9 puzzle are less than a fifth of its time, so even a free cache could save about 1% there. A lookup needs a hash, a memory access and a jump that is hard to predict.

**A stronger check behind a cache** does not pay either. Exact line support saves about 6% of the nodes at size 9, but takes 1.6 µs per line. With half of the checks answered by a table, the rest would still take several times as long as the whole solve now.

# Round 10: outdated candidates and one word for all borders

**Goal:** a better representation, fewer state changes, cheaper singles and clue checks. Can the clue checks be made optimal for near-empty, half-full and near-full lines alike?

**Answer:** 6% less time at size 9, 2% at size 8 and 1% at size 7, with the same search. Together with rounds 8 and 9 that is 8% to 11% at size 9, 5% to 6% at size 8 and 4% at size 7, and in WebAssembly 15%, 10% and 9%. Checks that adapt to how full the line is halve the checked cells, but save no time in native builds.

## Results

Validation puzzles, `max_solutions=2`. Each change is the median of 16 runs of 1,000 puzzles, every run a new process with the versions in random order. Counts are unchanged, so p99.9 (8,000 puzzles) only shows the speed. Only very long enumerations search differently, as the scores of lines now stop growing after half as many failures (`count_failure`): a size 9 one was the same up to 40 million nodes, but not at 100 million.

| Size | Against round 9 | Against round 7 | p99.9, 7 → 9 → 10 | WebAssembly against round 9 | Against round 7 |
|---|---|---|---|---|---|
| 5 | −3% | +4% | | | |
| 6 | −2% | −1% | | | |
| 7 | −1% | −4% | 15 → 15 → 15 µs | −5% | −9% |
| 8 | −2% | −6% | 30 → 32 → 30 µs | −6% | −10% |
| 9 | −6% | −11% | 97 → 82 → 78 µs | −10% | −15% |

On training puzzles the change since round 7 is −5% at size 8 and −8% at size 9. The slowest of the 8,000 validation puzzles takes 1.9 ms, the slowest corrupted one 24 ms. None timed out.

**Earlier rounds timed all versions in one process.** That repeats to 0.1%, but a version can be up to 5% faster or slower in all of it than in the next process. Differences of 1% to 3% in the rounds below are therefore uncertain.

## What made it faster

- **Placing leaves outdated candidates.** A placed candidate rules out others in its own layer of each view. It also used to clear its spot in all other layers, 14 of 16 writes at size 9. Nothing reads these, as the spot is no longer among the unplaced ones, so they stay. Only a clue check reads placed candidates as well; it masks them once per line. Alone this gains 1% to 2.5% at sizes 7 and 8 and nothing at size 9: the writes were almost free.
- **One word for the borders of all views** at size 9. The last row and column of a layer are 17 spots, so those of all three views fit one word. A search for singles covers four words instead of six. This is most of the gain at size 9.
- **The layer of a single is read as a binary number.** Bit k of the number is the union of the layers whose index has bit k. That is 12 operations for all singles of a word, instead of a sum over the layers for each.
- **The walk back collects what is lost,** not what is kept, and its arrays are in a struct. With plain pointers the compiler does not see that a walk has at most 8 cells and does not unroll it: 1% to 2%.
- **All lines are ranked without shifts by the line,** which compilers turn into operations on several lines at once.

## Checks that adapt to the line

After the tallest building is placed, the same split can be repeated: if the tallest digit that a side can still have is placed, everything behind it is hidden, so the side ends there and its clue is one lower. A near-full line shrinks to nothing, a near-empty one keeps its length.

| Per check, size 9 | Now | Split repeatedly |
|---|---|---|
| Cells | 4.95 | 2.43 |
| Clue checks | 100% | 70% |
| Search | same | same |
| Time, native, size 7 / 8 / 9 | | +4% / +2% / +2% |
| Time, WebAssembly, size 7 / 8 / 9 | | −3% / −4% / −5% |

It works as intended, and is optimal in the sense that no hidden cell is walked. But the cells it saves are the cheapest ones, walked in a loop the processor predicts well, and finding the split costs as much, whether it is searched for each time or stored in the node. It is left out: it needs more code and loses in native builds.

## Tried without gain

- **Counters per spot** as bit planes, updated on every removal, so that no search for singles is needed: the search takes half the instructions, removals take twice as many. +8% to +18%.
- **Clearing outdated candidates in batches:** +17% to +26%.
- **Trimming hidden cells inside the walk:** a third of the checked cells are always hidden, but leaving them out gains nothing.
- **A closed form for clues of 2,** 40% of the sides after the repeated split: 0% to +1.5% without the split. The prototype was not finished.
- **Walks of a fixed length without jumps** for the shortened sides: +1% to +8%, although a simulated processor mispredicts 20% fewer jumps.
- **Skipping more checks:** 75% of those left find something.

# Round 9: checks that wait, and cheaper checks

**Goal:** 10% less time at sizes 8 and 9 than before round 8, first by better decisions, then by cheaper nodes and checks. Do the early exits still pay, and are there better ones?

**Answer:** rounds 8 and 9 together save 4% to 9% at size 8 and 3% to 7% at size 9, depending on the puzzles and the run, and 6% and 9% in WebAssembly. That is short of 10% in native builds. Better decisions gave nothing more. The gain is from a new early exit, a shorter check and less bookkeeping.

## Results

8,000 validation puzzles per size, `max_solutions=2`, fastest of seven alternating runs, against round 7 and round 8:

| Size | Time, round 7 | Round 8 | Round 9 | Nodes, 7 → 8 → 9 | Clue checks | Cells checked | p99.9 |
|---|---|---|---|---|---|---|---|
| 5 | 1.3 µs | 0% | +7% | 1.9 → 1.9 → 1.9 | 18.7 → 18.7 → 14.5 | 48 → 48 → 43 | 4 → 4 → 4 µs |
| 6 | 2.7 µs | 0% | +1% | 4.8 → 4.8 → 4.9 | 33 → 33 → 27 | 106 → 106 → 93 | 9 → 8 → 9 µs |
| 7 | 4.6 µs | −2% | −3% | 9.2 → 9.2 → 9.2 | 54 → 53 → 44 | 205 → 200 → 174 | 15 → 14 → 15 µs |
| 8 | 6.7 µs | −2% | −4% | 15.5 → 15.8 → 15.8 | 80 → 78 → 65 | 346 → 335 → 291 | 29 → 29 → 31 µs |
| 9 | 10.7 µs | −2% | −3% | 24.1 → 24.9 → 25.1 | 112 → 108 → 94 | 544 → 524 → 466 | 86 → 83 → 98 µs |

On 4,000 training puzzles the change since round 7 is −8% at size 8 and −4% at size 9. Repeated runs differ by about 1%, and size 5 by several.

No puzzle timed out. The slowest of 8,000 took 0.9 ms before round 8 and 1.8 ms now. One corrupted puzzle takes 26 ms, 18 ms after round 8 and at most 2 ms before it.

WebAssembly in Node.js (SIMD build, 3,000 validation puzzles), against round 7: −3% at size 7, −6% at size 8 and −9% at size 9.

## The early exits

| Early exit | Effect |
|---|---|
| **Settled** (old): the walk back is left out if every walk ends right | Pays. Always walking back costs 3% to 5%. 34% to 40% of the checks stop here. |
| **Waiting** (new): only the tallest building is placed and the clue is 3 or more | 11% to 12% fewer cells, 0.3% more nodes, 2% to 3% less time |
| **One cell** (new): such a side always meets its clue | 0.3% to 1.3% |
| Stop walking back once everything reachable is needed | Would save 4% of the steps of the walk back, less than the jump costs |
| Walks of constant length without any jump, both sides at once | +19% to +23% |
| One loop per length, by a switch | +4% to +8% |
| Both sides in one word, or both walks in separate loops | +4% to +10% |

Brute force loses as the walk back is the expensive half (about 10 cycles per cell, 5 on the way there) and sides have 4 to 5 cells on average out of 8.

`CHECK_WAIT_CLUE` has a sharp lower end. With 2 the clues of 2 wait as well, which makes the search 5% to 6% larger at sizes 8 and 9, and with 4 the gain is mostly lost.

## Cheaper checks

- **The walk back spreads two sets of states at once.** Seen digits need the states above them, hidden digits need to know if a taller building stays. The second fits in the one bit per byte that the first leaves free. A check in isolation went from 76 to 63 cycles at size 9.
- **Lost candidates leave the line's own layer at once,** and one by one only in the other two views: up to 1%.
- **Lines are ranked in 32 bits:** up to 1%.
- How a condition is written matters as much as some of these: with the same work, `||` instead of `|` in the test for a waiting check cost up to 4%.

## Pairs of changes

Most single changes are exhausted, so some were tried together, with the counts on training puzzles:

- **All branching weights and all conditions for waiting at once:** 39 weights tuned together with CMA-ES save 2% of the predicted work before their own cost.
- **Waiting with two buildings placed as well,** for clues of 4 or more: 5% fewer cells, but 4% more nodes at size 9. Less than 1% in total.
- **Two guesses, then one propagation.** Most guesses are right, so a pair could share its propagation, and a failed pair is taken back one by one. It does not save checks: +4% to +8% predicted work. After all clues are settled it only turns singles into guesses.
- **A limit on the rounds of checks per node,** with the rest left to the next node: 0% to +3%. Repeating until nothing changes pays.

## Tried without gain

- **A separate rule once all clues are settled.** That is 7 of 26 guesses at size 9, but no rule saves more than 1%.
- **Singles right after the first loss** instead of after the batch: +1% to +2.5%. Other orders of the views: ±1%, up to +26%.
- **A list of clues instead of a list of lines:** −1% to +3%.
- Compiling with `-O2` or without vectorization: +1% to +8%.

# Round 8: how much is left, and guesses near the clue

**Goal:** fewer cell checks and fewer guesses. First find the ceiling with expensive heuristics, then distil the cheap part.

**Answer:** the ceiling is low. A one-step lookahead that costs nothing would save about 9% of the predicted work. One cheap term, the distance to the open clue, saves 2% to 4% of the time at sizes 7 to 9 and 4% to 5% of the checked cells. No other feature paid for itself.

## Results

4,000 validation puzzles per size, `max_solutions=2`, fastest of seven alternating runs:

| Size | Time, before | after | Change | Nodes | Clue checks | Cells checked | p99.9, before | after |
|---|---|---|---|---|---|---|---|---|
| 5 | 1.3 µs | 1.3 µs | +1% (noise) | 1.9 → 1.9 | 18.7 → 18.7 | 48 → 48 | 3 µs | 4 µs |
| 6 | 2.6 µs | 2.6 µs | 0% | 4.7 → 4.7 | 32.6 → 32.4 | 105 → 104 | 7 µs | 7 µs |
| 7 | 4.3 µs | 4.3 µs | −2% | 9.3 → 9.4 | 54.6 → 53.3 | 208 → 202 | 14 µs | 13 µs |
| 8 | 7.1 µs | 7.0 µs | −3% | 15.5 → 15.7 | 79.9 → 77.2 | 347 → 333 | 39 µs | 35 µs |
| 9 | 11.6 µs | 11.2 µs | −4% | 23.8 → 24.1 | 109.4 → 104.4 | 534 → 505 | 81 µs | 69 µs |

The tail is unchanged on average, but single puzzles change a lot in both directions. In 90,000 training and validation puzzles of size 9 the worst before was 25 ms of predicted work and is 4.9 ms now. In 49,000 corrupted ones, mostly unsolvable, it was 2 ms and is 17.5 ms.

WebAssembly in Node.js (SIMD build, 3,000 validation puzzles): −0.5% at size 7, −2% at size 8 and −5% at size 9.

## The ceiling

Predicted work against the rule of round 7, on training puzzles and without the cost of the heuristic itself:

| Search | Size 8 | Size 9 |
|---|---|---|
| The best of 256 randomized runs of each puzzle, luck included | −21% | −24% |
| Trying every place of the chosen digit and scoring the outcome, with the distance (6 tuned weights) | −9% | −9% to −11% |
| A linear score over line, digit and place with 37 tuned weights | −3% to −4% | −4% to −5% |
| Postponing checks by a score of 16 features | −1% | −1% |
| **The distance term (in the solver)** | −2% | −3% |

- **Why guesses cannot drop much:** about 20 of the 23 guesses before the first solution at size 9 lead straight to it. Only 2 to 3 are taken back. The search is short because the propagation is strong, not because it is lucky.
- **Why checks cannot drop much:** three in four checks settle a clue, rule out candidates or find a contradiction. Among the rest no cheap property predicts the outcome well enough to skip more.

## What made it faster

The 37 weights were tuned with CMA-ES, a black-box optimizer, on predicted work, with new puzzles in every step. Leaving out one feature at a time showed that beyond the terms already in the solver only two or three matter. The largest is the distance: a tall building near the open clue settles the clue early and hides the cells behind it, so later checks are shorter. It is a term that is linear in the place, one multiplication per candidate. `SEL_DISTANCE_WEIGHT` sets it, and any value from 0.5 to 4 gives most of the gain.

## Tried without gain

- **Guessing two candidates per node** before propagating: 15% fewer nodes at size 9, but 6% more cells and 5% to 14% more work, depending on when it is used.
- **Preferring guesses that leave another cell or digit with a single option:** about 5% fewer nodes, less than 1% less predicted work, and it needs the number of candidates of every neighbour.
- **Variants of the distance:** weighted by the clue, counting unplaced cells only, of the other line, or with a weight of its own for the tallest building.
- **Tuning all weights again:** the others stay. The optimum is flat, and two seeds disagree about the direction.

## Tuning tools

The coordinate sweep could not tell parameters apart: its shifts still came from a solver 20 to 250 times slower. They are measured again ([spsa-workflow.md](../development/spsa-workflow.md)).

# Round 7: one clue at a time

**Goal:** at least 30% fewer line checks by simple rules, and fewer weak guesses by refuting wrong ones early.

**Answer:** a third fewer checks and 11% to 15% less time, with a shorter solver. Refuting guesses early did not pay off, at the root or anywhere else.

## Results

4,000 validation puzzles per size, `max_solutions=2`, fastest of three alternating runs. Before is `495c35b`, round 3 started at `72e58e4`. The held-out training puzzles are 2,500 per size:

| Size | Start of round 3 | before | after | Validation | Held-out train | Since round 3 | p99.9, before | after |
|---|---|---|---|---|---|---|---|---|
| 5 | 2.4 µs | 1.5 µs | 1.3 µs | −11% | −11% | −45% | 5 µs | 4 µs |
| 6 | 5.3 µs | 3.2 µs | 2.7 µs | −15% | (not run) | −49% | 10 µs | 8 µs |
| 7 | 10.4 µs | 5.7 µs | 4.9 µs | −14% | −11% | −54% | 20 µs | 16 µs |
| 8 | 17.7 µs | 8.3 µs | 7.3 µs | −12% | −12% | −58% | 33 µs | 43 µs |
| 9 | 28.9 µs | 13.9 µs | 12.0 µs | −14% | −14% | −58% | 126 µs | 87 µs |

- **Checks:** a puzzle took about 122 sweeps over one side of a line at size 8 and 169 at size 9. Now it takes 81 and 109. The number of nodes changed by less than 1% at sizes 7 to 9 and by 2% to 3% at size 5.
- **Answers:** same number of solutions on every puzzle, and nothing timed out.
- **Tail:** size 8 has the only worse p99.9, on the validation puzzles; on the held-out training puzzles it fell from 45 to 34 µs, at size 9 from 104 to 47 µs. The worst single puzzle takes 10.4x as long as at the start of round 3 (size 9, below 0.3 ms).
- **Puzzles with one wrong clue** (size 9, three sets): −1% to −10%. One of them now takes 5.1 ms instead of 1.8 ms. Hard size 9 puzzles: −17%.
- **WebAssembly** (1,500 puzzles per size): −10%, −17%, −22% and −19% at sizes 5, 7, 8 and 9.

## What made it faster

- **Wait for the tallest building.** A line is not checked before its tallest building is placed. The root has already removed what the clues say about the empty line, and guesses place tall buildings first. This rule alone gives −4% to −7%.
- **Each clue on its own.** The two sides of the tallest building are independent. A clue that can no longer rule out anything is closed, while the other one stays open. Before, both sides were swept as long as one was open.
- **Less code.** Trying all places of the tallest building, joining the two sides and the shortcut for full lines are gone.

## Tried without gain

- **Only checking the side that gained a building:** 1.4 to 1.9 times as many nodes. The other side loses that digit, too.
- **Waiting for a second building** unless the clue is 2: about −1%, not worth a rule. Waiting for more makes the search much larger.
- **Stopping the first walk where the open cells end:** +2% to +7%.
- **The rule that one side must hold the second tallest building:** no difference.

## Refuting weak guesses early

The idea: place a candidate, propagate, and if that fails, remove it for good before the real guess. Which candidates to try, and up to which depth, were varied. Size 9, checks and nodes per puzzle on 2,500 held-out training puzzles (rows marked * on 1,500 to 3,000):

| What is tried | Nodes | Clue checks | Time |
|---|---|---|---|
| nothing | 23.8 | 109 | |
| the place that looks worst, at the root | 23.7 | 117 to 119 | +5% to +6% |
| every place of the chosen digit, at the root * | 23.7 | | +13% |
| the same down to depth 3 * | 23.5 | | +32% |
| the same, then the place that fills most, at the root * | 23.1 | | +10% |
| the same at every depth * | 15.2 | | +88% |
| the tallest building everywhere, at the root * | 23.5 | | +45% |

- **Too few wrong guesses can be seen early.** At the root 1 in 10 trials fails at size 9. A failed trial removes a single candidate, and it takes about 30 trials of the tallest building to save one node.
- **Only long searches could gain**, and starting the trials after 40 or 100 nodes made hard size 9 puzzles no faster.
- **Guessing the worst looking place on purpose**, so that it is refuted: −1% to +3% at the root, with up to 2.3 times the p99.9 at size 9.

# Round 6: candidates as bit planes

**Goal:** the 50% that rounds 3 to 5 missed at sizes 8 and 9, by a better order of the line checks and less bookkeeping.

**Answer: goal reached.** Since the start of round 3 the time fell by 52% at size 8 and by 50% to 51% at size 9 (49.8% on the held-out training sample). A new layout of the node gave nearly all of it. The order of the checks gave little, checking all changed lines at once 2% to 5%.

## Results

4,000 puzzles per size and sample, `max_solutions=2`, fastest of two alternating runs. Round 3 started at `72e58e4`, round 6 at `03613d5`. Times and p99.9 are of the validation puzzles:

| Size | Start of round 3 | before | after | Since round 3: validation | Train | Held-out train | p99.9, start of round 3 | before | after |
|---|---|---|---|---|---|---|---|---|---|
| 5 | 2.4 µs | 1.9 µs | 1.5 µs | −37% | −38% | −38% | 7 µs | 6 µs | 5 µs |
| 6 | 4.7 µs | 3.2 µs | 2.7 µs | −41% | −42% | −42% | 15 µs | 10 µs | 7 µs |
| 7 | 10.1 µs | 6.6 µs | 5.3 µs | −47% | −48% | −47% | 38 µs | 26 µs | 17 µs |
| 8 | 17.1 µs | 10.2 µs | 8.2 µs | −52% | −52% | −52% | 112 µs | 48 µs | 33 µs |
| 9 | 27.6 µs | 14.9 µs | 13.6 µs | −51% | −51% | −50% | 258 µs | 115 µs | 114 µs |

- **Answers:** same status and number of solutions on every puzzle. Nothing timed out.
- **Worst single puzzle** against round 3: 11.6x (size 9, 0.3 ms). More than 5x slower: 1 of 12,000 at size 8, 2 of 12,000 at size 9, none at the smaller sizes.
- **Puzzles with one wrong clue** (2,000 at size 9, three sets): −49% since round 3, −9% to −10% in this round. Hard size 9 puzzles: −55% and −14%.
- **WebAssembly** (this round, 1,500 puzzles per size): −9%, −16%, −20% and −13% at sizes 5, 7, 8 and 9.

## What made it faster

- **One bit per candidate, in three views.** The old node kept the digits of each cell and the places of each digit in each line. Every removal had to update both and look for new singles. Now each candidate is a bit in three stacks of bit planes, by column, by row and by digit. Singles are not tracked at all: adding up the planes shows all cells with one digit left, and all digits with one place left, a whole view at a time.
- **Cheap placements.** Placing a digit clears one spot in all planes and a cross in one plane. The view that found the single needs only the cross.
- **Checks in batches.** All lines that changed are checked before the next singles are placed, instead of placing singles after every line. That saves repeated checks: −2% at size 8 and −2% to −5% at size 9.
- **A single's plane without jumps.** Which plane a single is in is unpredictable, so it is computed instead of searched for: −3% to −5%.
- **Values stay in registers.** Small functions are always inlined and each plane is written once per placement. Without this the same algorithm took 6% to 12% longer.
- **Plain `-O3`.** With the new layout `-fno-tree-vectorize` no longer helps and is gone.

## Tried without gain

- **Order of the line checks.** With batches the order hardly matters, as nothing happens between two checks. Fixed geometric orders (reversed, columns and rows alternating) are level. Fewest open cells first is 2% to 5% slower, most open cells first is slower too.
- **Remembering the last check of a line:** about 1 of 87 checks could be reused.
- **Skipping the way back on a side the clue cannot restrict:** applies to a third of the sides, saves at most 1%. It is kept for lines whose tallest building has one place.
- **Copying only the needed half of a node, one compiled solver per size, several guesses per node, postponing checks of a second round:** no gain, or not at sizes 8 and 9.
- **Packing size 9 into one word per plane:** not faster.

## Follow-up: less bookkeeping, earlier contradictions, fewer guesses

None of these made the solver faster, so its code is unchanged. Times are the change in SGM on 2,500 training puzzles per size; differences below about 2% are not reliable.

| Idea | Size 8 | Size 9 |
|---|---|---|
| Scan all views at once, place everything found | +1.5% to +1.9% | −0.9% to +1.6% |
| Go on with the next view instead of starting over | +0.2% | +3.0% |
| Place all singles of a scan together | +3.2% | +3.3% |
| The same from four singles on | +2.2% | +2.8% |
| Scan the size 9 leftovers once per round | (−0.3% to +3.2%, not used at size 8) | −0.7% to +0.1% |
| Scan the leftovers only when all else is settled | (−0.3%, not used at size 8) | +3.7% |
| Views side by side, leftovers of all three in one word | +4.9% | +9.4% |
| Stop a line check when the first side cannot meet its clue | +0.5% | −1.0% |
| The same, side with the larger clue first | +2.2% | +0.4% |

- **Bookkeeping.** At size 9 a puzzle takes about 340 scans that find nothing and 70 that find something. The empty ones are cheap and predictable, and 70% to 80% of the others find one single only.
- **Contradictions within a line check.** Only 1% of the checks fail (0.8 of 85 per size 9 puzzle), and about half of those show after one side. No order can save more than that.
- **Guesses.** At size 9 fewer than 2 of 23 guesses fail at once. The others are only too weak: the cell with the fewest digits left fills 3.1 cells per guess, a random one 3.4 and the best one 5.0. Trying every place of the chosen digit and taking the one that fills most cells needs 29% (size 7) and 34% (size 8) fewer nodes, not counting the trials.
- **A cheap prediction** of that is the number of spots left with two candidates of which the guess removes one, as each gives a single. It saves 17% to 23% of the nodes, but no time: more guesses fail (+60% to +85%), and line checks and placements rise by 4% to 12%. The solver does about one line check per cell, however few guesses it takes. **The node count is therefore a poor measure of a branching rule.**
- **19 other rules** for the digit and the cell, ranked by line checks, placements and scans on 8,000 training puzzles per size: places of the digit in the crossing line, distance from the edge, settled lines, digits with few places, and mixtures. The best is level with the current rule before its own cost.

# Round 5: a general score and cheaper set-up

**Goal:** the same 50%, by a more general branching formula with parameters to tune, a better order of the line checks, candidates scored in parallel, better use of the cache and smaller nodes.

**Answer:** another 3% to 10% less time. Rounds 3 to 5 together save 22% to 46%, so the 50% is still missed. Set-up and scoring gave most of it.

## Results

12,000 validation puzzles per size (9,000 for sizes 5 and 6), `max_solutions=2`, fastest of two alternating runs. Before is `4d0762f`, the start of round 3 is `72e58e4`:

| Size | Start of round 3 | before | after | Validation | Train | Held-out train | p99.9, before | after | Over 5x, all samples | Rounds 3 to 5 |
|---|---|---|---|---|---|---|---|---|---|---|
| 5 | 2.4 µs | 1.9 µs | 1.9 µs | −3% | −4% | −5% | 6 µs | 6 µs | 0 | −22% |
| 6 | 5.2 µs | 3.9 µs | 3.7 µs | −7% | −6% | −7% | 13 µs | 11 µs | 0 | −29% |
| 7 | 8.7 µs | 6.2 µs | 5.7 µs | −8% | −8% | −8% | 24 µs | 21 µs | 1 of 36,000 | −35% |
| 8 | 14.3 µs | 9.3 µs | 8.7 µs | −7% | −8% | −7% | 44 µs | 43 µs | 8 of 36,000 | −39% |
| 9 | 23.2 µs | 14.0 µs | 12.7 µs | −9% | −10% | −9% | 98 µs | 101 µs | 33 of 36,000 | −46% |

- **Answers:** same status and number of solutions on every puzzle. Nothing timed out; the slowest took 1 ms.
- **Worst single puzzle:** 53x (size 9, below 1.1 ms).
- **Puzzles with one wrong clue** (size 9): −14%. One of an older set takes 10 ms, as before.
- **WebAssembly:** +3%, −3% and −9% at sizes 5, 7 and 9.

## What made it faster

- **Transposed set-up.** The places of a line's digits are the transposed digits of its cells. Word operations now turn a whole line at once instead of one candidate at a time: −5% at size 5 and up to −10% at size 9.
- **Unsettled lines first.** A line whose clues are sure to be met has little left to contradict.
- **Low clues first.** Among similar lines the one with the smaller sum of clues is chosen, weighted by the new `SEL_CLUE_WEIGHT`: about 2% to 4% at size 9.
- **Blame for guesses.** The two lines of a guess that fails at once count a failure. That is worth up to 1% at size 9, and protects against rare long searches: one unsolvable puzzle went from 109 to 10 ms.
- **Scores without jumps.** Score and index share one number, so that choosing is a plain maximum over all lines: −2% to −4%.
- **Smaller nodes, whole words.** Marking placed cells in the cell itself saves 8 bytes. What matters is that the size is a multiple of 8: 516 bytes instead of 528 cost 5% of the run time.

## Tried without gain

A size 9 puzzle causes about 10 first-level cache misses in 38,000 memory accesses, so there is nothing to win from memory order.

- **A general formula:** 25 terms on the solver's work counters, searched automatically and checked on held-out puzzles. Apart from the terms above, no term gained more than 1%: candidates in the line, digits with two places, height and places of the tallest open building, places of the digit in the crossing line, products of the candidate counts, decaying failures, non-linear failures. Choosing among all lines' cells at once gave no fewer nodes.
- **Order of the line checks:** fewest open cells first saves 1% to 1.5% of the work and costs as much to find. Checking full lines first is free and gains nothing. Failures, clues and index: within 1%.
- **Parallel removal of candidates:** clearing a place for four digits per word took 4% to 19% longer, as only two or three digits are affected.
- **Loops of fixed length** in the line check, both sides in step: up to 9% slower. A simulator counts many mispredicted jumps there, the processor predicts them.
- **Queueing singles without jumps,** copying nodes in blocks, removing the givens' digits in bulk: no gain or slower.

# Round 4: guess tall buildings in tight cells

**Goal:** the rest of the 50% that round 3 missed, by better guesses, a better order of the line checks, and fewer needless checks.

**Answer:** another 7% to 16% less time. Rounds 3 and 4 together save 19% to 40%, so the 50% is still missed. Better guesses gave most of it, one kind of needless work a little, and the order of the checks nothing.

## Results

15,000 validation puzzles per size (10,000 for sizes 5 and 6), `max_solutions=2`. Round 4 against its start (`a55b98d`, fastest of three alternating runs), and both rounds against `72e58e4` (separate runs, fastest of two):

| Size | Before round 4 | after | Validation | Train | Held-out train | p99.9, before | after | Worst single puzzle, all samples | Over 5x | Rounds 3 and 4 |
|---|---|---|---|---|---|---|---|---|---|---|
| 5 | 2.1 µs | 1.9 µs | −7% | −7% | −7% | 5 µs | 5 µs | 1.7x | 0 | −19% |
| 6 | 3.6 µs | 3.3 µs | −9% | −10% | −11% | 11 µs | 10 µs | 2.3x | 0 | −25% |
| 7 | 7.9 µs | 7.0 µs | −11% | −11% | −12% | 31 µs | 26 µs | 5.4x | 2 of 45,000 | −29% |
| 8 | 12.8 µs | 11.1 µs | −13% | −12% | −15% | 64 µs | 53 µs | 7.4x | 11 of 45,000 | −34% |
| 9 | 16.7 µs | 14.2 µs | −15% | −16% | −16% | 159 µs | 106 µs | 81x (1.6 ms) | 74 of 45,000 | −40% |

The machine's speed changes between runs, so compare times only within a run.

- **Answers:** same status and number of solutions on every puzzle, also with corrupted clues and givens. Nothing timed out.
- **Slowest puzzle:** 2.1 ms in these samples. One corrupted size 9 puzzle takes 6 to 10 ms.
- **No gain without solutions:** the infeasible sets take the same time (+1%) and corrupted size 9 puzzles −1%. A set of 110 size 9 puzzles picked for being hard for earlier versions is 2% slower, with a worst case of 324 µs instead of 121 µs. `8_easy50` and `9_small` take 21% and 22% less.
- **WebAssembly:** −12%, −17% and −26% at sizes 5, 7 and 9.

## What made it faster

- **A tall building in a tight cell.** For every guess on 2,500 to 6,000 training puzzles per size, a full search told whether it could still be completed. At size 9 the old rule guessed wrong in 7.8% of the cases. A model learned from 18 features got 5.5%, and just adding the number of digits left in the cell to the old rule 5.4%. In the solver, two simplifications then worked as well or better: take the line's tallest unplaced building instead of the digit with the fewest places, and let the digits left in the cell decide alone, with the crossing line only for ties.
- **Settled lines skip the backward sweep.** When every way to complete a line obeys its clues, there is nothing to remove.
- **No single is queued by its own placement.**
- **One weight less.** Only the ratio of the two branching weights still matters, so `SEL_FAILURE_WEIGHT_*` says how many open cells a failure counts for.

## Tried without gain

- **Order of the line checks:** highest index first (+0.5%), alternating rows and columns (+3%), fewest or most open cells, most failures, highest clues (+5% to +11%). Choosing a line costs more than a better order saves.
- **Two open cells left:** trying both fillings settles the line exactly, so it needs no check once it is full. At sizes 7 to 9 only 4% to 9% of the checks are of this kind, and most of them settle the line already: −1% at size 5 at first, +0.4% to +2% in the final solver.
- **Settled sides:** the side of a line in front of or behind its tallest building can be settled alone. Skipping its sweep gained nothing more. Not checking the line after a placement on a settled side took 24% longer at size 9: that building is no longer available to the other side, and the check would have found it.
- **Trying every guess and keeping the one that settles most:** a third fewer nodes at size 7, but three times as many at size 9, as the most restrictive guess is often wrong.
- **Choosing the cell with the fewest digits first:** 8 to 11 times the time at size 9.
- Clues in the choice of the line or the place, the tallest building of the whole grid first, a closed form for clue 2 (+4% to +8%), copying nodes word by word.

# Round 3: choosing the line first

**Goal:** cut the SGM time by another 50%, and test whether line support should be skipped on some lines or nodes.

_This describes the solver of `a55b98d`. Round 4 replaced its choice of digit and place._

**Answer: the goal was missed.** The time falls by 13% to 28%, with a smaller tail at every size but a few much slower single puzzles at size 9. Skipping line support never paid.

## Results

Baseline is commit `72e58e4`, the result of round 2. 15,000 puzzles per size and sample (10,000 for sizes 5 and 6), fastest of three alternating runs, `max_solutions=2`. Times and p99.9 are of the validation puzzles.

| Size | SGM, before | after | Train | Held-out train | Validation | p99.9, before | after | Worst single puzzle, all samples | Puzzles over 5x |
|---|---|---|---|---|---|---|---|---|---|
| 5 | 2.3 µs | 2.0 µs | −13% | −13% | −13% | 7 µs | 5 µs | 1.4x | 0 |
| 6 | 5.2 µs | 4.3 µs | −17% | −16% | −17% | 17 µs | 14 µs | 2.4x | 0 |
| 7 | 10.0 µs | 7.9 µs | −21% | −21% | −21% | 38 µs | 31 µs | 4.7x | 0 |
| 8 | 17.0 µs | 12.7 µs | −25% | −25% | −25% | 83 µs | 64 µs | 5.7x | 4 of 45,000 |
| 9 | 27.1 µs | 19.5 µs | −27% | −28% | −28% | 268 µs | 180 µs | 130x (3.4 ms) | 68 of 45,000 |

- **Answers:** same status and number of solutions on every puzzle, also with corrupted clues and givens. Nothing timed out; the slowest puzzle takes 3.9 ms.
- **`max_solutions=1`** (3,000 puzzles per size): 13% to 25% less.
- **Benchmark sets:** `7_easy500` −19%, `8_easy50` −23%, `9_small` −30%, the size 7 and 8 infeasible sets −6% and −11%.

## What made it faster

- **Line, then digit, then place.** The solver used to score every candidate of the grid. Now it scores the lines and looks only into the best one ([how-it-works.md](../how-it-works.md#branching)). That is less work per choice and also gives 5% to 11% fewer nodes.
- **Full lines are only counted.** A line without open cells needs no line support, just the number of visible buildings.
- **Line support on whole digits.** Its input and output are the places per digit, as the node stores them, so no table lookup per cell is needed, and a line that loses nothing is left at once.
- **The root** reads the clue masks once per line.
- **Compiler flags** `-O3 -fno-tree-vectorize`. Vectorized loops read masks that were just written one by one, and wait for those writes.

## Skipping line support

The idea: on an almost solved grid, guessing should be cheaper than checking. Change in SGM time on 3,000 training puzzles per size:

| Skip line support | Size 5 | 7 | 8 | 9 |
|---|---|---|---|---|
| on lines with at most 2 open cells | +0.1% | +2.1% | +4.6% | +6.2% |
| when at most 4 cells of the grid are open | −1.2% | −0.2% | −0.1% | −0.2% |
| at most 8 | −0.5% | −0.1% | −0.1% | −0.2% |
| at most 12 | +2.8% | +0.6% | +0.1% | 0.0% |
| at most 18 | +22.8% | +3.8% | +1.3% | +0.5% |

Also without gain: a limit on the candidates of a line (+11% and more at size 8), checking only some lines per node, only until the first failure or only at every second or third depth (+3% to +257%), and a limit on the checks at the root (−0.5% to +2.9%, with single puzzles up to 185x slower).

The reason is the hit rate: whatever class of checks one looks at, by the digit placed, the open cells or the tallest building, line support finds something to remove in about half of them (20% to 80%). A check costs far less than the child node that a wrong guess opens.

## What is left

With a limit of two solutions, 97% (size 7) to 99.8% (size 9) of the training puzzles have a second solution, and it is found right after the first. So nearly all the time goes into reaching one solution. At size 9 that is about 18 child nodes of half a microsecond each and 4.5 µs for the root, without one dominant part. Another 50% needs fewer nodes, not cheaper ones.

Tried without gain: more terms in the choice, other line orders, remembering the last conflict, dropping the search for digits with one place in a line (−7% at size 5, +21% at size 9), profile-guided optimization, unrolling and Clang.

## WebAssembly

SGM on 3,000 training puzzles per size, Emscripten 7.0.5 in Node 22, solver only:

| Size | Round 2 with SIMD | Now, no SIMD | Change |
|---|---|---|---|
| 5 | 2.2 µs | 1.9 µs | −15% |
| 6 | 4.8 µs | 4.1 µs | −15% |
| 7 | 9.3 µs | 7.7 µs | −18% |
| 8 | 16.2 µs | 13.0 µs | −20% |
| 9 | 26.1 µs | 20.3 µs | −22% |

SIMD changes the new solver by no more than 3% in either direction. So there is one binary again, without SIMD, and every browser gets the fast one.

# Round 2: a smaller core without effective depth

_This describes the solver of `72e58e4`. Round 3 replaced its branching, vectorized scoring and SIMD build._

**Goal:** cut the shifted geometric mean (SGM) time by another 50%, by tuning that depends on the depth if that helps, and without the effective-depth system if not.

**Answer:** depth-dependent tuning gained nothing, so the system is gone. A rewritten core takes 51% to 73% less time at sizes 7 to 9. **Sizes 5 and 6 miss the goal** with 36% and 43%. Nothing timed out.

## Results

Baseline is commit `98fdadf`, the result of round 1. Setup as in round 1, 15,000 puzzles per size and sample (10,000 for the size 5 and 6 training and validation samples), with the fastest of two or three alternating runs.

| Size | Train SGM, before | after | Train | Held-out train | Validation |
|---|---|---|---|---|---|
| 5 | 3.6 µs | 2.3 µs | −36% | −36% | −36% |
| 6 | 9.0 µs | 5.1 µs | −43% | −43% | −43% |
| 7 | 20.3 µs | 10.0 µs | −51% | −51% | −51% |
| 8 | 50.3 µs | 16.9 µs | −66% | −68% | −67% |
| 9 | 95.1 µs | 25.9 µs | −73% | −73% | −73% |

| Size | Train p99.9, before | after | Worst single puzzle, all samples | Puzzles over 5x |
|---|---|---|---|---|
| 5 | 10 µs | 7 µs | 1.9x | 0 |
| 6 | 26 µs | 16 µs | 2.5x | 0 |
| 7 | 66 µs | 37 µs | 2.7x | 0 |
| 8 | 211 µs | 79 µs | 5.3x | 1 |
| 9 | 775 µs | 233 µs | 13.4x | 8 |

- **Answers:** both solvers reported the same status and number of solutions on every puzzle, also on puzzles with corrupted clues and givens.
- **Slowest puzzle after the change:** 1.7 ms, against 17 ms before.
- **`max_solutions=1`** (3,000 puzzles per size): 36% to 73% less.
- **Enumerating all solutions** (200 puzzles per size): 35% less at size 5, 48% at size 6 and 44% at size 7. Sizes 8 and 9 were not measured.
- **Benchmark sets:** `7_easy500` −51%, `8_easy50` −62%, `9_small` −81%, the size 7 and 8 infeasible sets −58% and −73%.

Against the start of round 1 the two rounds together come to about 81%, 82%, 85%, 90% and 93% less time for sizes 5 to 9. This is multiplied from the two reports, not measured in one run.

## Does the depth matter?

- **Old solver:** moving the knots of its schedules changed the time by no more than the noise, or made it slower.
- **New solver:** a branching weight that depends on the depth or on the number of placed cells, and line support that only runs at some depths, gave no gain. A fixed weight of 1.4 does as well for every size.

So the effective depth, its warps, the schedules and the prepared tables were removed. Four parameters are left of 54 (118 before round 1), a branching weight per size group and the weight of failures, and `src/c/core` and `src/c/parameters` went from about 5,900 lines to 2,000.

## What made it faster

- **One relaxation instead of three kernels.** A set of line states fits one machine word. It removes slightly less than exact line support, so there are about as many nodes, but each costs a fraction.
- **A small node.** About 510 bytes, copied once per branch. There is no undo log and no running entropy.
- **Closed lines.** Lines that can no longer violate their clues are not checked again in that subtree.
- **Vectorized scoring.** The score is a sum of small integers, which GCC vectorizes on its own at `-O2` (SSE2 on x86-64). The source is plain C without intrinsics.
- **Failure counts in the score.** These mainly cut the tail: without them the size 9 p99.9 is about twice as high, and the average 3% to 4%.

## What limits sizes 5 and 6

A size 5 puzzle already takes only two nodes and 2.3 µs, so there is little search left to save. Loading the puzzle, building the root and storing the solution are a larger share there, and any solver has to do them.

## Things to know

- **The work model was recalibrated** for the new counters (`WORK_COUNTERS v4`). The SGM references of the tuning objective still describe an older solver.
- **The speed relies on automatic vectorization.** Built with `-fno-tree-vectorize` the solver returns the same answers but takes 13% (size 5) to 94% (size 9) longer. GCC vectorizes at `-O2` from version 12 on; older versions need `-O3`. For WebAssembly see below.
- **Tuning tools stay,** with four parameters to tune. Winners files that name removed parameters are rejected.

## WebAssembly

SGM time on 3,000 training puzzles per size with Emscripten 7.0.5 in Node 22, best
of three or four runs, solver only (no text parsing). Runs differ by a few percent:

| Size | Before (`98fdadf`) | Now, without SIMD | Now, with SIMD (default) | Native |
|---|---|---|---|---|
| 5 | 3.6 µs | 2.4 µs | 2.2 µs | 2.3 µs |
| 7 | 17.1 µs | 12.6 µs | 9.1 µs | 9.3 µs |
| 8 | 59.6 µs | 26.1 µs | 15.5 µs | 15.6 µs |
| 9 | 152.9 µs | 44.4 µs | 26.1 µs | 24.3 µs |

`make wasm` built both. `solver.js` loaded the SIMD binary, and
`solver-nosimd.wasm` in browsers without WebAssembly SIMD, mainly Safari 15.4
to 16.3. Older browsers cannot run the loader that Emscripten 7 generates. The SIMD build needs `-msimd128 -fno-unroll-loops`:
with `-msimd128` alone Clang unrolls the scoring loops before it could vectorize
them, which gains nothing. Without SIMD, `-fno-unroll-loops` is 7% to 21% slower.

# Round 1: line support, branching and setup

This describes the solver of `98fdadf`. Round 2 replaced its line tables, interval relaxation, exact DP, entropies and schedules.

**Goal:** cut the shifted geometric mean (SGM) time on the training puzzles by 70% against the state of the open pull requests, without timeouts and without a much heavier tail.

**Answer:** every size from 5 to 9 takes about 70% less time, size 9 about 74%. Nothing timed out, and the 99.9th percentile is less than half of what it was at every size. At size 9, about 3 to 4 in 10,000 single puzzles are more than 5x slower, the worst 34x (17 ms). A 90% reduction was the next goal and was not reached; see "What 90% would take".

### Setup

- **Baseline:** commit `d562f84`, with value probing and the recalibrated parameters.
- **Puzzles:** drawn from `puzzle_bank/tuning_data`, `max_solutions=2`. Parameters were chosen on training puzzles only; the second training sample and the validation puzzles are held out from that. A second sweep after the simplification confirmed no change on fresh puzzles.
- **Builds:** `native_fixed` as built by `skyscraper_native.build`, both versions.
- **Timing:** both solvers run in one process on one thread, alternating, on a shared 4-core cloud machine. The faster of two repetitions counts. A limit of 2,000,000 nodes per puzzle, never reached, stands in for a timeout.
- **SGM shifts:** 28, 130, 330, 840 and 2200 µs for sizes 5 to 9.

### Results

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

### What changed

- **Line tables, up to size 8** (`line_table.h`). The permutations of a line are grouped by clue pair, with one bit set per height and position. Exact support takes a few word operations per removed candidate. On lines with few permutations this costs as much as the clue-bound check and replaces it.
- **Interval relaxation for wide lines** (`line_interval.h`). A line with many candidates keeps only the occupied interval instead of the occupied positions. The result is a superset of the exact support at a small fixed cost. `CP_INTERVAL_MIN_WIDTH` sets the switch.
- **No candidate cache.** Branching used to keep a sorted list of transitions with its own refresh, rescore and sort periods. Now every branching step scores all open transitions in 16-bit integers. This removed the cache code and 14 parameters (`SEL_PERIOD_*`, `SEL_CACHE_*`).
- **Running line entropies.** Each removal updates the entropy of its lines, so the branching score reads them instead of adding them up.
- **No scheduled pass, no value probing.** Line support on the lines an assignment changed makes both redundant ([how-it-works.md](../how-it-works.md)). This is a simplification rather than a speedup, except at size 9 (4–9% less time).
- **Root domain in one pass.** The clue bounds and the givens' singles come from precomputed masks, and all tables that depend only on the size are kept between puzzles.
- **No clock in the solver.** The CPU clock is a system call and was read at every main node. Time limits are now the runner's job: it stops the solver through the stop flag.
- **Tuning.** The parameters were searched again for the new costs.

### Things to know

- **Building the line table** costs about 35 µs at size 6, 0.3 ms at size 7 and 0.7 ms at size 8, once per solver instance and again when the size changes. A single command-line solve pays it in full, and so does a batch that alternates sizes.
- **Memory:** a solver instance grew by about 0.5 MB, almost all of it the line table.
- **Recalibrate before tuning:** the work model and the SGM reference times describe the old solver. Several work counters stay 0 and two have a new meaning (`work_instrumentation.h`).
- **Some new defaults sit at a bound** of their range, for example `WEIGHT_TOTAL_SCALE_LE7` and `_S8`, `MIN_ENTROPY_SCALE_S8` and `EFFECTIVE_DEPTH_C0`. A new sweep may want wider ranges.

### What 90% would take

At 90% less time a size 5 puzzle would take 1.2 µs and a size 9 puzzle 38 µs. Fewer nodes cannot get there: the geometric mean is already 2, 4, 8, 13 and 26 nodes for sizes 5 to 9. Setup and the root domain are about a third of the time at size 5, 10% at size 7 and 3% at size 9; the rest is the search, spread over line support, singles and scoring. So the cost per node would have to fall to a third.

A separate prototype shows what a new core could do. It packs a line into one machine word and builds permutation lists on demand, without entropy bookkeeping, work counters or tuning parameters:

| Size | This solver | Prototype |
|---|---|---|
| 5 | −70% | −87% |
| 6 | −70% | −84% |
| 7 | −70% | −80% |
| 8 | −70% | −64% |

(4,000 training puzzles per size, best of three; size 9 was not measured.) It misses 90% too, loses at size 8, and would be a second solver to maintain, so it was not adopted.

### Tried without gain

- Lists of the remaining permutations of each line, kept along the search: 4% faster to 26% slower.

- Branch-free and constant-count variants of the DP kernel, and removing candidates from a line in bulk.
- A memo table for line support: at most 3% of the calls hit it.
- Hall-type pruning of positions a height must take: 2–3% at best.
- `-O3`: about 6% faster at sizes 5 to 7, nothing at size 8 and 5–10% slower at size 9, so the flags stay as decided in [compiler-profiles.md](compiler-profiles.md). Profile-guided optimization gained nothing.
