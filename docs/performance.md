# Compiler profiles and performance

The default build is `-Wall -Wextra -Werror -O3 -flto` for
the CLI and the same optimisation flags for the Python libraries. It was
`-O2 -flto` when the measurements below were made, with an older solver; the
current one is up to 9% faster with the new flags
([solver-speedups.md](solver-speedups.md)). This page
covers the opt-in compiler profiles, the measurement tool, and the Phase 6
measurements that decided which profiles to keep (see
[repository-restructure.md](repository-restructure.md)).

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

The other candidates were measured and then removed. Their results are below.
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

## Measurements

All measurements used GCC 13.3 on a shared 4-core Intel Xeon cloud VM.

Across the session the VM reported different processors (2.1 GHz with a
32 KiB L1i, later 2.3 GHz with a 64 KiB L1i). Absolute times are therefore
only comparable within one run. Every comparison below pairs profiles within
the same rounds.

### Candidates: pinned, paired run (9 profiles, 5 rounds)

The table gives the median per-round CPU-time ratio against `baseline`, with
the range in brackets.

| Profile | Flags | representative | heldout9 | enumerate | instructions/node |
|---|---|---|---|---|---|
| control (identical binary) | | +2.4% [-6.7%, +3.2%] | +0.7% [-0.6%, +1.4%] | +0.3% [-0.6%, +0.4%] | ±0 |
| o3 | `-O3` | -0.0% [-6.2%, +4.5%] | -1.4% [-2.2%, +0.2%] | -0.1% [-0.7%, +0.2%] | -5.6% |
| pgo-use | `-fprofile-use` after training | -1.2% [-3.3%, +3.5%] | +0.1% [-0.9%, +1.3%] | -0.6% [-0.9%, -0.3%] | -4.1% |
| inline | `-O3` inlining budgets | +1.0% [-5.0%, +2.1%] | -1.0% [-1.8%, +1.1%] | -0.2% [-0.7%, +0.1%] | -0.3% |
| ipa-clone | `-fipa-cp-clone` | -1.4% [-3.6%, +3.3%] | +0.1% [-0.4%, +0.5%] | -0.0% [-0.3%, +0.5%] | +0.2% |
| reading the instance's copy | `-DSKY_MUTABLE_PARAMETERS` | +1.2% [-4.6%, +4.5%] | +0.2% [-0.7%, +1.5%] | +0.5% [+0.1%, +1.0%] | +0.8% |
| x86-64-v3 (with FMA) | `-march=x86-64-v3` | -8.6% [-12.4%, -4.6%] | -14.8% [-16.4%, -13.7%] | -2.2% [-3.0%, -1.7%] | -6.2% |
| x86-64-v3, no contraction | `-march=x86-64-v3 -ffp-contract=off` | -9.0% [-12.8%, -7.7%] | -13.4% [-15.2%, -12.4%] | -2.0% [-2.5%, -0.1%] | -6.5% |

In a separate 5-round run, `-march=x86-64-v2` measured -0.3%, +1.5% and
+0.3% against a control at +0.3%, -0.1% and -0.3%.

An earlier run of 3 unpinned rounds measured `-fno-lto` at +70% to +108% CPU
time, -44% parallel throughput and +68% instructions per node. That effect
is far outside any noise.

### Final run (kept profiles, 3 rounds)

| Profile | representative | heldout9 | enumerate | easy | 4x parallel | instructions/node | I1 / D1 misses per node |
|---|---|---|---|---|---|---|---|
| baseline | 3.628 s | 6.476 s | 5.555 s | 0.915 s | 5690 puzzles/s | 6799 | 0.23 / 7.98 |
| control | +2.6% | +0.8% | -0.2% | -5.8% | +0.3% | 6799 | 0.23 / 7.99 |
| x86-64-v3 | **-10.0%** | **-13.6%** | **-2.0%** | -2.1% | **+9.7%** | 6356 (-6.5%) | 0.29 / 7.99 |

The time columns are median per-round ratios. On `easy` (0.9 s) the control
ranges from -6.6% to +5.2%, so that workload resolves only large effects.

Python libraries (unpinned, 3 rounds; total setup / solve time, solve change
against default `native_fixed`):

| Library build | representative | heldout9 | enumerate | easy |
|---|---|---|---|---|
| default `native_fixed` | 33 ms / 3416 ms | 23 ms / 6377 ms | 0.5 ms / 5677 ms | 20 ms / 765 ms |
| default `native_tunable` | 34 ms / +0.4% | 27 ms / +6.6% | 0.5 ms / +1.8% | 22 ms / +8.0% |
| x86-64-v3 `native_fixed` | 35 ms / -5.8% | 25 ms / -15.4% | 0.5 ms / -3.5% | 19 ms / -5.9% |
| x86-64-v3 `native_tunable` | 32 ms / -8.8% | 23 ms / -14.4% | 0.6 ms / -2.1% | 20 ms / -3.7% |

### Correctness

Every profile and library build produced the same solution and node counts
on every instance of every workload: 17,726 puzzles per profile.

That includes the `-march=x86-64-v3` build that uses FMA (GCC emitted 17
fused multiply-adds). On baseline x86-64 there is no FMA, and
`-ffp-contract=off` produced a byte-identical binary.

## Decisions

These were made for the solver before v2.0.0, whose default was `-O2 -flto`. For
the current solver `-O3` is faster and is now the default
([solver-speedups.md](solver-speedups.md)); the parameter arrays and
`run_tree_search` named below are gone.

- **Default flags: unchanged.** No portable option beat `-O2 -flto` by more
  than the noise.
- **LTO stays.** Without it, cross-file inlining is lost: 242 functions
  remain instead of 52. The solver then needs 68% more instructions per node
  and up to twice the CPU time.
- **Parameter representation: one data model, one getter shortcut.**
  - Every instance owns a copy of its parameters, and the solver reads them
    only through `solver_params(instance)`.
  - In the CLI and `native_fixed` (no setter compiled) the copy always
    equals the defaults, so the getter returns the `static const` default
    object instead. LTO then folds every scalar parameter into an
    immediate. Only three `lea`s still address `g_default_params`, to pass
    the object to code that indexes its arrays (`init_puzzle_from_argv`,
    `run_tree_search`). The robustness harness checks the invariant.
  - Reading the instance's copy instead (the `SKY_MUTABLE_PARAMETERS`
    build, as in the tunable libraries) costs 0.8% more instructions per
    node and 0.2–0.5% CPU time in the pinned CLI run.
  - A small test program showed why. GCC folds reads only from a `const`
    object with a static initializer. A `const` member filled once at
    runtime, or a `const` pointer to the defaults stored in the instance,
    is still loaded at every use.
  - The unpinned library run showed `native_tunable` 0.4–8% slower with
    default flags but faster in one workload with `x86-64-v3`. This is
    within that run's unpinned noise.
- **Setup time is small**: 4–5 µs per puzzle, about 1% of the solve time
  on `representative` and under 3% on the setup-dominated `easy` workload.
  It is the same for fixed and tunable libraries and for both flag sets.
- **Removed profiles** (none gained beyond the noise):
  - `-O3`: 26% larger code; it executes 5.6% fewer instructions but gives no
    time gain.
  - PGO: 19% larger code and a three-step build; 4.1% fewer instructions, no
    time gain.
  - `-fipa-cp-clone` and the `-O3` inlining budgets. LTO at `-O2` already
    makes 9 IPA clones.
  - `-march=x86-64-v2`.
  - `-ffp-contract=off` on its own: identical code on x86-64.
  - `-fno-lto` and `-DSKY_MUTABLE_PARAMETERS` (as a CLI profile):
    diagnostics, answered above.
- **Kept: `x86-64-v3`.** The gain comes from BMI1/2 bit operations
  (`shlx`, `shrx`, `andn`, `blsr`) and AVX moves. It needs a CPU from 2013
  or later, so it is an opt-in profile, not the default. Its
  `-ffp-contract=off` keeps results bit-compatible with the default build;
  allowing FMA gave no additional speed.
- **Data cache: unaffected.** D1 misses per node are the same for every
  candidate: the data layout decides them, not code generation.

## Not measured

- FMA targets other than x86-64, such as aarch64 (none available).
- Larger datasets than these workloads (minutes per profile and round).
