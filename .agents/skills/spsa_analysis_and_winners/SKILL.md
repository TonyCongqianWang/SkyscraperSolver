---
name: spsa_analysis_and_winners
description: Analyze SPSA winner files and run provenance, interpret tuning and validation reports, and prepare or apply selected parameter updates to the solver and tuning defaults.
---

# SPSA tuning, analysis and winners

Run commands from the repository root. Keep downloads, proposed winners, analysis
scripts and reports under `scratch/`. Read [docs/development/spsa-workflow.md](../../../docs/development/spsa-workflow.md)
for detailed CLI options and SGM shifts; follow [repository rules](../../AGENTS.md)
for phase boundaries and verification. For remote artifacts, use the
[Kaggle run skill](../kaggle_kernel_runs/SKILL.md).

## Establish the sample and baseline

- Distinguish notebook versions, completed tuning runs, checkpoints and winner
  files. A notebook that errors or reaches Kaggle's execution limit during
  comparison can still have a valid final tuning winner. Use the winner JSON's
  `complete` flag and final/checkpoint label; do not filter final winners solely
  by validation success. Report missing or incomplete runs separately.
- Winner text files are intentionally sparse: only parameters actually tuned for
  that mode/size are written. Active parameters with zero final movement remain
  included; frozen parameters are excluded. Never fill absent entries with zero
  or treat unrelated historical defaults as tuned observations.
- Use `active_parameters`, `tune_mode` and size from provenance. For historical
  full files, exclude other sizes and inactive parameters. Relevant math names
  end in `_LE7`, `_S8`, or `_S9`; strategy names can be shared across sizes.
- Prefer recorded `initial_parameters` (projected physical starts), then recorded
  defaults. The analyzer can parse an archived `param_metadata.py` without
  executing it. Current defaults are an explicitly unverified fallback, not
  historical evidence. Local files without sidecars need an explicit baseline
  assumption; preserve them and report results with/without them when useful.
- Retain seeds, dataset identities, source revisions/hashes, direction counts,
  iterations, batch sizes and worker settings. Detect repeated copies/checkpoints
  of one run; do not count them as independent seeds. Equal rounded values alone
  do not establish that independently seeded runs are duplicates.

## Analyze directional evidence

```bash
python3 -m skyscraper_tools.tuning.analyze_spsa_runs 'scratch/kaggle/v*/spsa_winners*.txt' \
  --alpha 0.05 --json scratch/analysis.json
# Add --size 8 or --size 9 when that restriction is part of the requested analysis.
```

The analyzer keeps strict size/mode/provenance/optimizer cohorts, including
`directions`. Its statistical helpers are in `src/python/skyscraper_tools/tuning/spsa_statistics.py`.

- Use an **exact two-sided binomial sign test** against a 50/50 up/down null.
  Exclude numerical ties from the trial count and report up/down/tie counts and
  the actual per-parameter sample size. Use two sides when direction is chosen
  after inspecting the data.
- Use **Holm correction** at declared family-wise alpha (default 0.05). Correct
  all examined parameter/cohort tests together, not only promising rows or
  separately selected directions. The CLI reports raw `P SIGN`, adjusted
  `P HOLM` and the supported direction. There is no fixed 80% agreement rule.
- When the user requests a synthesis across script revisions, verify common
  starts and relevant data/settings first. Show subgroup directions and medians
  (e.g. one versus four directions, run lengths, machines). Pool compatible
  directional evidence explicitly; do not silently disable cohort safeguards.
  For a custom pooled table, call `binomial_sign_test(up, down)` for each row,
  then `adjust_direction_tests(all_parameter_rows, alpha)` across the whole
  declared family. Its hypothesis family differs from the strict CLI's family.
- Report median physical values and displacement alongside significance. The
  legacy `S_ratio = abs(median - start) / population_std` and its spread labels
  are descriptive heuristics, not significance tests or selection thresholds.
- Sign tests assume independent runs and a defensible fair-sign null. Shared
  data, optimizer/projection bias and subgroup disagreements matter. A small
  p-value establishes repeatable drift under that model, not runtime benefit or
  an optimum. Do not interpret a p-value as the probability a change is good.

A useful result includes sample/provenance coverage, proposed medians, directional
counts and adjusted p-values, subgroup checks, weaker/contradictory trends, and
an apply-ready file containing only the selected changes. Validation evidence
concerns whole winner vectors; it does not isolate each parameter's effect.

## Interpret current tuning and comparison output

- `spsa_tune.py`, `sweep_tune.py` and `compare_performance.py` run puzzles on
  the Python interface (`InterfaceRunner`) with puzzles from
  `puzzle_bank/tuning_data/{le7,s8,s9}.sqlite`; there are no solver
  subprocesses or parameter environment variables. The objective solves with
  `max_solutions=2` (sidecar `max_solutions`; CLI-era runs mixed -s 1 and -s 0
  and are a different cohort). The default `work` objective scores predicted
  work on `work_tunable`; `--nodes-time` scores elapsed (monotonic) native
  time (`setup_ns + solve_ns`, workers pinned to reduce noise)
  and nodes, under a wall-clock limit. Older sidecars call that measure
  `cpu_seconds_setup_plus_solve`; it was elapsed time all along. Read the
  sidecar's `evaluation` (variant, budgets, penalty, `build_info`, work model
  hash), `datasets` (database identity) and `timeouts_total` before comparing
  runs.
- Training timeouts are charged budget × `timeout_penalty` (default 4) at
  per-group budgets of milliseconds to a second; INVALID/ERROR rows stop a run
  instead of being charged. See docs/development/spsa-workflow.md "Budgets, timeouts and
  failures" for the clocks and the work watchdog. A high `timeouts_total` means the budgets were
  binding, so check it before trusting a winner.
- `spsa_tune.py` defaults to eight perturbation directions, partitioning the batch
  budget between them. `--directions 1` retains the single-direction mode. Record
  `--seed`; missing seeds are generated and saved in the winner sidecar. With the
  work objective the seed reproduces the whole run.
- Final values normally use SWA. The final table shows projected start, final
  physical value and absolute change. Sensitivity is average absolute combined
  raw gradient before normalization; it is unavailable for one direction,
  although absolute parameter changes are still shown.
- `GradNorm(T/N)` is the L2 norm of the raw gradient across parameters.
  `GradEMA(T/N)` is its running scale; `GradNormalized(T/N)` is the norm after
  division by it, which the step uses. There is no momentum. Time and node
  gradients have separate EMAs. A large norm alone does not imply a large step:
  `--step-cap` and `--trust-radius` bound the step and the distance from the
  start, and `Spikes` counts pairs whose loss blew up (`--spike-ratio`).
  Older logs show `GradNormClipped(T/N)` instead, which was clipped.
- Post-tuning comparisons run tuned against default parameters on one
  `native_tunable` runner, on a seeded `val` subset (`--comparison-count` 10000,
  `--comparison-seed` 271828). `--compare-train` adds the first 10% of the
  training puzzles.
  Standalone: `compare_performance.py --database PATH --split val [--size N]
  [--winners FILE]`.
- Comparisons default to two balanced AB/BA rounds, fixed worker settings and
  one unmeasured warmup per worker/arm. Current comparison timeout is **10 s**
  of wall-clock time per puzzle;
  **PAR-4** assigns each timeout **40 s** in timing summaries. These are configurable
  with standalone `--timeout`/`--timeout-penalty` or tuning
  `--comparison-timeout`/`--comparison-timeout-penalty`.
- Timeouts remain in timing metrics and do not invalidate comparisons. Solver
  errors, missing/misaligned results and known solution-count mismatches do.
  Node metrics use only pairs completed by both arms, with sample counts; never
  invent a final node count for a timeout. All-timeout sets have valid penalized
  timing statistics but unavailable node statistics.
- Report solved/timeouts/errors, decisive wins and within-10%-of-fastest wins.
  A solve beats a timeout; both-timeout cases get neither a win nor a timing tie.
  Two successful times within the configurable 10% tolerance are ties and both
  receive a near-best win. Counts are per-round medians/ranges, not additional
  independent puzzles. Preserve JSONL measurements and JSON per-instance outcomes.
- Legacy timeout-excluding/invalid reports and different timeout penalties must
  be labeled separately. Interface records carry solution counts; CLI-era stdin
  records have null counts, which are not correctness verification.

## Apply selected changes when authorized

Use a sparse `#define NAME VALUE` or `NAME = VALUE` file, not a full historical
winner dump. Respect the user's current scope and standing authorization; an
analysis task does not itself launch a new SPSA sweep or benchmark experiment.

```bash
python3 -m skyscraper_tools.tuning.apply_winners scratch/selected_winners.txt
make norm
make re
micromamba run -n solver make test
micromamba run -n solver bash setup_and_tune.sh
```

The apply script updates `config/parameters.toml` (the compiled `default`,
and the tuning start unless `--no-update-tune`) and regenerates the C and
Python parameter code (`make generate`; see `docs/development/parameters.md`). It skips
frozen parameters (issue #110) with a warning, so older winner files cannot
move them. `make check-generated` must pass. Inspect the diff for only selected entries and effective formatting
precision. Require **zero Norminette errors** and report notices separately.
`setup_and_tune.sh` without arguments builds the Python interface libraries
without launching tuning. If mamba's cache lock is inaccessible, a workspace-local
`XDG_CACHE_HOME="$PWD/scratch/mamba_cache"` can be used. Report verification and
any limitations before starting broader experiments.

The tuning databases are built with `python -m skyscraper_tools.puzzle_data
generate` (see [puzzle_data/README.md](../../../src/python/skyscraper_tools/puzzle_data/README.md));
their identity is in each sidecar. Older runs used the text banks in
`puzzle_bank/spsa_datasets/`, which are only in the git history.
