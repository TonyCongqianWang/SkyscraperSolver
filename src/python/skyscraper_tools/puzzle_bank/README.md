# Puzzle bank generation

The current datasets are `unique/v1/minimal/size_N.json` and
`curated/v1/size_N.json` for sizes 4–9, and the v2 training puzzles. They are
release assets, not files in the repository; see "Pages builds" below. The
generator writes to the same paths below `puzzle_bank/`.

They were rated with the solver of v1.0.0. The current solver needs far fewer
nodes, so its counts do not fit the difficulty limits below. A new bank is
planned in
[#173](https://github.com/TonyCongqianWang/SkyscraperSolver/issues/173).

The generator samples Latin squares using MCMC, groups canonical solutions
modulo board D4 symmetries, and verifies each minimal configuration with the
native solver (`-s 2`). Minimized means locally irreducible, not globally
minimum cost. The sampling is not proven uniform.

Run `make`, install `src/python/skyscraper_tools/generation/requirements.txt`, then
execute `bash scripts/generate_unique_banks.sh`. The wrapper generates minimal banks
and calls `fill_curated.py` to add mixed clue/given candidates directly from
the minimal banks. Curated quotas are in
`puzzle_bank/curated/v1/quotas.json`. The filler retains existing puzzles,
regrades them, and stops when quotas are satisfied or its configured stall
limit is reached. No quotas are guaranteed achievable.

Difficulty levels, ordered from easiest to hardest:

`very_easy`, `easy`, `medium`, `hard`, `very_hard`,
`extreme`, `extreme_plus`, `extreme_plus_plus`.

The levels are heuristic solver-search thresholds, not human-tested ratings.
`curate.py` contains the shared grading policy, and
`fill_curated.py` is the primary curation path.

For a fresh bank, set `"difficulty_policy": "linear_main_nodes"` in its
quota config and point `--output` to a separate directory. This policy
scores a puzzle as `total_nodes + 4 * main_nodes`. The two are the same
number since the solver has no lookahead; new banks also store
`clue_checks` and `cells_checked`. The v2 collection config
uses the historical `quadratic_main_nodes` policy. Both use inclusive caps
of 25, 50, 100, 200, 400, 1,200, 3,600, 10,800, 32,400, and 97,200.
Scores above 97,200 are Extreme+++++. Set unused tiers to zero or omit
them. The v1 website exporter reads the legacy bank format.

The same filler can collect separate training and multiplayer banks. Use a
split config with positive soft quotas for each size, pool, and wanted tier.
The [linear v2 quotas](../../../../puzzle_bank/curated/v2/linear-quotas.json) specify
600,000 training and 1,400,000 multiplayer puzzles, with at most 40% of
each board filled with givens. The original quotas file documents the
earlier quadratic run.

```bash
python -m skyscraper_tools.puzzle_bank.fill_curated \
  --config puzzle_bank/curated/v2/linear-quotas.json \
  --source scratch/pages-banks/unique/v1/minimal \
  --exclude scratch/pages-banks/curated/v1 \
  --output scratch/curated-v2-local
```

Split mode uses NumPy to sample batches of clue and given masks before
native uniqueness checks. It defaults to eight solver workers and keeps
up to three batches per worker in flight. Results are committed in draw
order. Use
`--workers` to override that count, including when resuming a run made
with a custom count. Accepted puzzles checkpoint in SQLite. Run the same
command with the same config, solver, and input banks to resume. Each
canonical solution group belongs to one pool.
`--exclude` selects the previous curated bank, which defaults to v1.
Use `--exclude-checkpoint` to also exclude an earlier split collection.
The deduplication check accounts for rotations and reflections. The hard
cap is a per-tier multiple of its soft quota. The local output includes
two compressed JSON Lines files and a size-and-tier coverage report.
Scored banks use `extreme_1plus` through `extreme_5plus` as JSON keys.

The GitHub Pages builder `web/build_site.py` validates the hydrated banks,
publishes curated records sharded by size and difficulty under
`/assets/puzzles/curated/v1/` and `/assets/puzzles/curated/v2/`, and computes percentiles and histograms for
solver nodes, main nodes, visibility clues and given cells. Published JSON is
not required to match repository file layout. Historical internal version
labels in the v1 archive are normalized to public v1 by the exporter.

Pages builds use public release assets from `puzzle-banks-v2-linear` by
default. The repository variable `PUZZLE_BANK_RELEASE_TAG` can select
another published data release. The build downloads
`puzzle-bank-v1.tar.gz` and `puzzle-bank-v2-training.jsonl.gz`, stages them,
and serves the resulting JSON shards from the Pages origin. The v1 archive
includes the published minimal bank. Build that archive with
`python -m skyscraper_tools.puzzle_bank.release_assets pack-v1 --output <directory>`.
See the [local Pages build instructions](../../../../web/README.md) to stage the
input banks for curation or site development.
Use the training export for the v2 release asset. Keep the multiplayer
export and the collection database in private storage. Data-only release
tags use the `puzzle-banks-` prefix.

Tests: `python3 -m pytest tests/python`.
