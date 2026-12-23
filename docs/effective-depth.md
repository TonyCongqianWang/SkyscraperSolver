# Effective-depth scheduling and entropy migration

This ports the methodology onto newer main while preserving
independent positive/negative lookahead and the latest tuned defaults.
No SPSA campaign or performance claim accompanies it.
The baseline is main `ad5c908`, including its 2.5× numerical rescaling
(subject to integer truncation) and subsequent tuning adjustments.

## Scheduling coordinate

For each node, with `N = size * size`:

```
d = tree.depth / N
s = (N - num_unset) / N
D = depth_warp[size](d)
S = num_set_warp[size](s)
alpha = clamp(c0 + cD*D + cS*S + cDD*D*D + cDS*D*S + cSS*S*S, 0, 1)
effective_depth = (1 - alpha)*D + alpha*S
```

The quadratic produces the blending factor. There is no additional coordinate
spline after it. Effective depth estimates the useful lifetime of work at the
node; entropy separately measures remaining domain freedom. All parameter
schedules intentionally share this coordinate, including nodes at actual tree
depth zero.

Both warps use the existing piecewise-linear convention: fixed endpoints
`(0, 0)` and `(1, 1)`, with tunable ordinates at `.25`, `.50`, `.75`. The size
categories remain `<=7`, `8`, `9`. Both initialize to identity in every category.
The shared coefficients initialize to `(.5, .1, -.1, 0, 0, 0)` in the order above.
The warps are strictly increasing: their ordinates lie in `[.02, .98]` and
registry constraints keep each at least `.02` above the previous one, in
SPSA, sweeps and run aggregation alike: SPSA and run aggregation project onto
the bounds and every constraint at once
(`param_metadata.project_onto_constraints`), a sweep limits each candidate's
interval by its partners. Alpha is clamped to `[0, 1]`, so
effective depth stays a blend between the warped depth and the warped
number of set cells. Unordered warps let effective depth fall as the search
went deeper, which sent the schedules back towards their root values.

All schedule tables contain `(physical_depth, set_cells)` pairs. The lookup
index is `physical_depth * 82 + set_cells`, recomputed at each pruning entry,
including entries from lookahead. A propagation assignment therefore changes
the schedule even when physical depth stays fixed. The formula and the
lookup share the same count of set cells, which includes input givens: a
puzzle with givens starts further along the schedule. (The count used to
exclude givens, because the tuning sets had none.) The tables occupy about
893 KiB, versus about 11 KiB previously; at most 6,724 coordinate pairs are
initialized per board size. This retains constant-time lookup without mutable
per-node schedule caches. There is no separate root schedule or rounded root
bucket. Actual tree depth zero uses the same table as every other node, so
propagation at the physical root can move its scheduling coordinate.

Actual tree depth retains all search, transition, nesting, bound, and
solution-registration semantics.

## Boundary policy

The schedule spline is a nonuniform Catmull/Hermite curve with knots at
`0`, `1/64`, `.25`, `.50`, `1`. The fixed `1/64` location targets early progress
in the same normalized coordinate for every size; before warping, it equals
one physical step at size 8, approximately 0.77 steps at size 7, and 1.27 at
size 9. This point belongs to the parameter schedules, not the progress warps.
The spline uses centered-secant tangents at interior knots and one-sided
secants at endpoints, accounting for the unequal knot spacing. Values and
first derivatives are continuous at every knot. As before, evaluation outside
`[0,1]` continues the first/last cubic segment without clamping the input.
Alpha and effective depth are unrestricted, so tuning can extrapolate beyond
either progress signal and beyond the nominal schedule interval.

The existing nonnegative floor on schedule outputs is preserved. Integer
schedules round to nearest integer and now saturate at `INT_MAX` to avoid an
undefined conversion after extreme cubic extrapolation. Double schedules keep
their existing nonnegative floor. There is no entropy-dependent runtime cap
and no runtime requirement that a pruning gate remain reachable.

## Entropy units and parameter migration

Every `*_MIN_ENTROPY_*` threshold except the line ratios (`*_LINE_*`) is an integer in
entropy units and compares directly with `remaining_entropy`.

`compute_max_entropy` uses the actual integer cell/constraint weights and
per-domain truncation used by the domain representation. Thus the reference is
the entropy of a genuinely empty grid, including when SPSA changes the entropy
scale or the cell/constraint weight ratio. Initialization assigns this value to
both `puzzle->max_entropy` and the empty node's `remaining_entropy`, before clues
and givens are applied. Subsequent domain reductions lower `remaining_entropy`
while the maximum stays fixed, so information supplied by the puzzle already
counts as progress. The redundant full-domain initialization scan and its
helpers are removed; an independent scan remains in tests as a reference.
This simplification preserves the previous initialization values.

Each pruning method has its own threshold schedule:
`CP_MIN_ENTROPY_*` (visibility propagation over scheduled lines),
and `LA_MIN_ENTROPY_*` (the lookahead). Below its threshold a method is not scheduled at all. Visibility
propagation also skips lines whose relative entropy lies outside
`CP_LINE_MIN_ENTROPY_*` .. `CP_LINE_MAX_ENTROPY_*`.

The validity check after a grid operation in the main search can also
propagate visibility on the lines it checks, with
the `CHECK_*` parameters: `CHECK_MIN_ENTROPY_*` is the entropy below which
the check does not propagate, `CHECK_LINE_MIN_ENTROPY_*` and
`CHECK_LINE_MAX_ENTROPY_*` bound the relative line entropy, and
`CHECK_CONT_MIN_ENTROPY_*` decides whether rounds after the first keep
propagating. (Until December 2026 these were `PRUNE_MIN_ENTROPY_MAIN_PROP_*`
and `MAIN_CONSTR_LOCAL_MAX_ENTROPY_*`; see the name table in
[pruning-schedule.md](pruning-schedule.md#parameter-names).)
Inside lookahead probes the check only tests the clues of the lines. (The
probes' own propagation settings, `PRUNE_MIN_ENTROPY_LA_PROP_*`,
`LOOKAHEAD_CONSTR_LOCAL_MAX_ENTROPY_*` and `LOOKAHEAD_CONTINUE_SLOPE_*`, and
`MAIN_CONTINUE_SLOPE_*` were removed in December 2026: the probes' gate never
opened, and the slopes did not change any result.)

For every scheduled parameter, migrate the former `ROOT_<NAME>` to
`<NAME>_P00` (coordinate 0), and the former `<NAME>_P00` to `<NAME>_P1_64`
(coordinate 1/64). The `.25`, `.50`, and `1` parameters retain their names and
values. Apply this mapping simultaneously, so a former root value is not moved
twice. All 18 schedules have these five knots. The former root
parameters are now ordinary zero-knot ordinates; the root-specific routine and
metadata names are removed. The migration preserves the remaining parameter
count, and every knot remains available in the existing joint tuning mode. The ordinate values are
preserved, but the curves between them intentionally change.

## Joint tuning and validation

The extern variables, metadata/defaults, winner mapping, physical/environment
serialization, and override generator include the full model. Default
`tune-mode=all` jointly exposes both warps, all six shared coefficients and
every schedule for the chosen size. No separate campaigns are needed.
Warp bounds are `.02–.98`, with the ordering constraints above; coefficient
bounds are `-8–8`, including zero and negative interactions (widened after
sweep winners reached the old `-2–2` and `-4–4`); entropy thresholds range over
`0–2,567,700`, which allows thresholds above empty entropy. With default SPSA
`c=.03`, warp perturbations are `.0054` and coefficient perturbations `.012` in
physical units.

Focused checks cover initialization, every physical depth/set-count pair for
sizes 4–9, quadratic interactions, nonmonotone warps, extrapolated coordinates,
integer saturation, production routing at physical root and non-root nodes, exact knot
interpolation and first-derivative continuity, entropy normalization, all scaling
paths, reseeding, joint activation, and serialization/generator coverage. The
C evaluation harness runs with undefined-behavior sanitization.

Validation for this draft:

- `make norm`: zero errors.
- `make re`: successful with repository warning/error and optimization flags.
- `make test` with six scratch fixtures: correct enumeration, `-s 10`, and exact
  counts; includes the known two-solution regression, 576 empty order-4 Latin
  squares, and near-complete grids of sizes 4, 7, 8, 9. Four contradictory-given
  fixtures separately confirm the expected CLI rejection.
- `bash setup_and_tune.sh` without arguments: successful baseline build,
  environment-override generation/build, and unapply in a scratch copy.
- Python regression suite: all 83 tests pass.

Micromamba is unavailable in this environment; the last two repository commands
used the available solver Python virtual environment. Setup generated its
binaries and transient parameter sources in `scratch/`. No SPSA sweep, broad
benchmark, or hard-instance investigation was launched. These checks establish
bounded correctness coverage, not release or performance validation.
