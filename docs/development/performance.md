# Compiler profiles and performance

The default build is `-Wall -Wextra -Werror -O3 -flto` for
the CLI and the same optimisation flags for the Python libraries. It was
`-O2 -flto` when the profiles were measured, with an older solver; the
current one is up to 9% faster with the new flags
([solver-speedups.md](../experiments/solver-speedups.md)). This page
covers the opt-in compiler profiles and the measurement tool. The measurements
that decided which profiles to keep are in
[compiler-profiles.md](../experiments/compiler-profiles.md).

## Profiles

`make PROFILE=<name>` adds the profile's flags to the default ones. It builds
into `obj_profiles/<name>/<variant object directory>` and produces
`skyscraper_solver_<name>`. Profiles combine with the instrumented variants:
for example, `INSTRUMENT=1 PROFILE=x86-64-v3` builds
`skyscraper_solver_work_x86-64-v3`.

| Profile | Extra flags | Use |
|---|---|---|
| `baseline` | none | The reference for comparisons. Its code is byte-identical to the default build. |
| `x86-64-v3` | `-march=x86-64-v3 -ffp-contract=off` | For x86-64 CPUs with AVX2, BMI1/2 and FMA (Intel Haswell and AMD Excavator, 2013–2015, onwards). It solved 2–15% faster with identical results. It is not portable: the binary stops with an illegal instruction on older CPUs. |

`-ffp-contract=off` stops GCC from fusing multiplies and adds into FMA
instructions. The profile therefore keeps the default build's floating-point
rounding, and the measurements found no speed cost.

The Python libraries take the same flags at build time:

```sh
PYTHONPATH=src/python python -m skyscraper_native.build \
    --cflags "-march=x86-64-v3 -ffp-contract=off"
```

The other candidates were measured and then removed. Their results are
in [compiler-profiles.md](../experiments/compiler-profiles.md).
No profile ever used `-Ofast`, `-ffast-math` or value-changing reassociation.

## Measurement tool

```sh
PYTHONPATH=src/python python -m skyscraper_tools.benchmarking.compare_profiles \
    --profiles baseline,x86-64-v3 --control --rounds 5 --pin 1,0,2,3 \
    --cachegrind --output scratch/profiles.json
```

The tool builds the listed profiles, then runs every binary in `--stdin`
mode on the workloads below. The first profile is the reference.

| Workload | Puzzles | Max solutions |
|---|---|---|
| `representative` | even lines of benchmarkSet7 and benchmarkSet8 (8000; sizes 7 and 8) | 2 |
| `heldout9` | odd lines of benchmarkSet9 (4400; size 9) | 2 |
| `enumerate` | 10 benchmarkSet8_subset30 puzzles on even lines of benchmarkSet8 | all |
| `easy` | benchmarkSet7_easy500 ten times, plus both infeasible sets (5316); setup-dominated | 2 |

The odd lines of benchmarkSet7 and benchmarkSet8 are never measured. They
trained the PGO candidate.

The tool reports:

- every instance's solution and node counts, which must not change between
  rounds and are compared with the reference;
- the median wall-clock time and the time per node;
- per-round ratios against the reference. Every round runs all profiles in
  a rotated order, single-process runs are pinned with `--pin`, and the
  report gives the median and range of these ratios.
- `--control`: a byte-identical copy of the reference binary, timed like a
  profile. Its ratios show the measurement noise.
- puzzles per second with `--parallel` copies of `representative`. These
  run in separate rounds after the single-process ones. When parallel runs
  were mixed in, the single-process run that followed each one was slowed by
  up to 13%.
- `--cachegrind`: simulated instructions and cache misses per node on the
  first 400 `representative` puzzles (all of size 7). The tool fixes the
  simulated caches (32 KiB 8-way L1s, 8 MiB 16-way last level); valgrind
  otherwise copies the host's caches.
- binary size, functions, IPA clones (`.constprop`, `.isra`, `.part`,
  `.cold`) and the instructions that address `g_default_params`.
- `--library`: the Python interface's `native_fixed` and `native_tunable`
  libraries, timed through `solve_batch(timing=True)` with setup and solve
  time separate. The reference set (`baseline`, default flags) and each
  `--library-build NAME=FLAGS` set are built into their own directories
  under the work directory, never the package's shared build directory.
  NAME must be a plain file-name component (letters, digits, `.`, `_`, `+`,
  `-`), so each set gets a distinct directory.
