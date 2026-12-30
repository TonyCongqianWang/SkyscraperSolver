# Static website and assets

The site is published on GitHub Pages. All processing and random selection run
in the browser, with no server-side endpoints.

Production publishing runs when website files, the curated bank's settings or the
exporter change on `main`, and when a GitHub release (solver or data) is
published. It can also be started manually on `main`. Only runs on `main` may
deploy, so the run for a release just starts another one there. The workflow
downloads the puzzle banks from the newest data release, then builds the latest
stable solver release and the most recently published prerelease if it was
published after the stable release.
Each solver is compiled and smoke-tested from its own tagged checkout.

The demo's **Solver version** dropdown defaults to the stable release. If there
is no stable release, it offers and defaults to the latest prerelease alone.
Older prereleases are omitted. “Newer” refers to publication time, not tag
spelling. Drafts and bare tags are excluded. With no published versions at all,
publishing fails with a clear error rather than deploying unreleased code.
Published versions must include the WASM adapter and `web/smoke_test.cjs`;
`scripts/build_wasm.sh` (from `main`) builds both the current layout
(`make wasm`: the adapter in `src/c/interfaces/wasm/` solves through the
native C ABI, `include/skyscraper/solver_api.h`) and the flat `src/` layout
of earlier releases (adapter in `web/wasm_api.c`);
`v0.9.1` can supply the initial build even while marked as a prerelease.

To publish a new puzzle bank, publish a data release from `main`. Nothing else is
needed. Its tag must start with `puzzle-banks-`, and it needs the assets
`puzzle-bank-v1.tar.gz`, `puzzle-bank-v2-training.jsonl.gz` and
`puzzle-bank-v3-training.sqlite`. Drafts and prereleases are not used. To serve
another data release, start the workflow "Publish puzzle-bank API and WebAssembly
solver" manually with its tag as `bank_tag`. This lasts until the next run.

CI's WASM job still builds the code under test on `main` pushes and pull
requests. PR website previews also build the PR's solver so changes can be
reviewed before release.

- `/`: homepage, with links to `/demo/`, `/curated/`, and `/assets/`
- `/demo/`: WebAssembly solver demo; defaults to dark unless opened from the homepage
  with `?from=index&theme=light`. Direct `?theme=light` and
  `?theme=dark` links select the initial theme; a client-side toggle updates the
  query without reloading. The back-to-index link appears only for `from=index`.
- `/curated/`: difficulty distribution, percentiles and histograms
- `/assets/`: browsable asset directories and `/assets/index.json` endpoint catalog
- `/assets/solver/versions.json`: available versions, tags, loader paths, and default
- `/assets/solver/release/` and `/assets/solver/prerelease/`: selected published builds
- `/assets/solver/`: default compiled solver, WASM and worker; a formatted usage guide
  appears *beneath* the directory listing (the parent `/assets/` listing has no
  extra description). The guide is maintained in `web/solver-description.html`.
- `/assets/puzzles/unique/v1/minimal/size_N.json`: unique puzzle banks
- `/assets/puzzles/curated/v1/metadata.json`: available size/difficulty counts
- `/assets/puzzles/curated/v1/statistics.json`: precomputed explorer statistics
- `/assets/puzzles/curated/v1/N/LEVEL.json`: published curated shards
- `/assets/puzzles/curated/v2/` and `/assets/puzzles/curated/v3/`: the same files for
  these banks. The shards of v3 are compressed: `N/LEVEL.json.gz`
- `/assets/puzzles/puzzles.js`: browser-side random, indexed and ID-based puzzle API

Import the API as an ES module from the deployed site:

```js
import { getRandomPuzzle, getPuzzleById, getPuzzleByIndex, getMetadata } from
  "https://tonycongqianwang.github.io/SkyscraperSolver/assets/puzzles/puzzles.js";
const puzzle = await getRandomPuzzle({ size: 7, difficulty: "extreme_plus" });
const samePuzzle = await getPuzzleById(puzzle.puzzle_id);
const indexed = await getPuzzleByIndex({ version: "v3", size: 7, difficulty: "hard_5", index: 42 });
```

For indexed lookup, supply a size, difficulty and zero-based index below
`(await getMetadata(version)).sizes[size][difficulty]`. Positions are local to
that shard. Use the returned `puzzle_id` for sharing.

For random lookup both filters are optional. Selection is uniform across matching records,
with replacement. The module downloads only the selected shard, caches
in-flight and completed requests, and evicts failed requests for retry.
The default is still `version: "v1"`. For the current bank, pass `version: "v3"`
with difficulty keys from `easy_1` to `extreme_20`. The archive `version: "v2"` has
keys such as `extreme_1plus` or `extreme_5plus`, shown as Extreme+ through
Extreme+++++. The curated explorer opens the newest available bank. Select another
in the bank menu or with `?bank=v1`.
The clues, givens and solution are arrays of numbers for every bank. They are
copies, so they can be changed.
The v3 bank needs `DecompressionStream`: Chrome 80, Firefox 113, Safari 16.4 or newer.

To read a v3 shard without the module, unpack it with gzip. In a browser:

```js
const response = await fetch("https://tonycongqianwang.github.io/SkyscraperSolver/assets/puzzles/curated/v3/9/hard_3.json.gz");
const unpacked = response.body.pipeThrough(new DecompressionStream("gzip"));
const { puzzles } = await new Response(unpacked).json();
```

Each puzzle includes source metadata, size, difficulty, and a version-tagged `puzzle_id` (`v1:<size>:<difficulty>:<original-id>`), while preserving the original `id`. `getPuzzleById` parses that ID and loads only the corresponding shard; unknown IDs reject with `RangeError`. The API is a
JavaScript module, not a dynamic HTTP JSON endpoint.

Download the newest public banks (v3 included once it is released) and generate the
static site with the commands below. They need an authenticated `gh` and Emscripten.

```sh
bash scripts/build_wasm.sh . public/assets/solver/solver.js
bash web/prepare_puzzle_banks.sh  # BANK_TAG=... selects another data release
export PYTHONPATH=src/python  # or: pip install -e .
python3 web/build_site.py --output public --bank-root scratch/pages-banks
```

Without a staged `versions.json`, local builds and PR previews receive a single
“Development build” option. Production stages its version manifest and each
selected build before generating the site. The top-level `solver.js` and
`solver.wasm` remain copies of the default build for existing API consumers.
`web/endpoint_registry.py` is the shared route registry that creates
intermediate indexes and the machine-readable catalog. Generated pages and
API paths are relative, so GitHub Pages project-site prefixes work.
