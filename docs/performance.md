# Compiler profiles and performance

The default CLI build is `-Wall -Wextra -Werror -O2 -flto`. It has not
changed. This page describes the opt-in profiles for comparing other flags,
the measurement tool, and the first measurements (Phase 6 of
[repository-restructure.md](repository-restructure.md)).

## Profiles

`make PROFILE=<name>` adds the profile's flags to the default ones. It builds
into `obj_profiles/<name>/<variant object directory>` and produces
`skyscraper_solver_<name>`. Profiles combine with the instrumented variants:
for example, `INSTRUMENT=1 PROFILE=o3` builds `skyscraper_solver_work_o3`.

| Profile | Extra flags | Purpose |
|---|---|---|
| `baseline` | none | the default build in a profile directory; its `.text` is byte-identical to `make` |
| `no-lto` | `-fno-lto` | how much link-time optimisation contributes |
| `o3` | `-O3` | |
| `ipa-clone` | `-fipa-cp-clone` | IPA constant-propagation cloning (part of `-O3`) |
| `inline` | `-finline-functions --param max-inline-insns-single=200 --param max-inline-insns-auto=30` | the `-O3` inlining budgets alone |
| `fp-contract-off` | `-ffp-contract=off` | floating-point contraction disabled |
| `mutable-params` | `-DSKY_MUTABLE_PARAMETERS` | instance-held parameters (as in `native_tunable`) against the `static const` defaults |
| `x86-64-v3`, `x86-64-v3-fp-contract-off` | `-march=x86-64-v3` (and `-ffp-contract=off`) | x86-64 only; a target with fused multiply-add, where contraction can change rounding |
| `pgo-generate`, `pgo-use` | `-fprofile-generate -fprofile-update=single`; `-fprofile-use -fprofile-partial-training` | profile-guided optimisation |

PGO takes three steps: build `pgo-generate`, run it on training puzzles, then
build `pgo-use`. Each `pgo-use` object reads its counts from the matching
`.gcda` file in the `pgo-generate` object directory. `make PROFILE=pgo-use
clean` forces a rebuild after retraining. The comparison tool does all three
steps.

No profile uses `-Ofast`, `-ffast-math` or other value-changing
reassociation.

## Measurement tool

```sh
PYTHONPATH=src/python python -m skyscraper_tools.benchmarking.compare_profiles \
    --profiles baseline,o3,pgo-use --rounds 3 --cachegrind \
    --output scratch/profiles.json
```

The tool builds the listed profiles, then runs every binary in `--stdin`
mode on fixed workloads. The rounds are interleaved, and the profile order
rotates in each round. The first profile is the reference.

| Workload | Puzzles | Max solutions |
|---|---|---|
| `representative` | even lines of benchmarkSet7 and benchmarkSet8 (8000; sizes 7 and 8) | 2 |
| `heldout9` | odd lines of benchmarkSet9 (4400; size 9, never used for PGO training) | 2 |
| `enumerate` | 10 benchmarkSet8_subset30 puzzles on even lines of benchmarkSet8 | all |
| `easy` | benchmarkSet7_easy500 ten times, plus both infeasible sets (5316); setup-dominated | 2 |
| `train` (PGO only) | odd lines of benchmarkSet7 and benchmarkSet8 | 2 |

For each profile the tool reports:

- a signature of every instance's solution and node counts, compared with
  the reference;
- the median user CPU time over the rounds, and CPU time per node;
- puzzles per second with `--parallel` copies of `representative` running at
  once;
- with `--cachegrind`, valgrind's simulated instructions and cache misses per
  node, on the first 400 `representative` puzzles (all of size 7);
- binary size, the number of functions and IPA clones (`.constprop`, `.isra`,
  `.part`, `.cold`), and the instructions that still address
  `g_default_params`.

`--library` additionally times the Python interface's `native_fixed` and
`native_tunable` libraries, with setup and solve time reported separately.
`--library-build NAME=FLAGS` adds library builds with extra flags.

## Results (first run)

The setup was GCC 13.3 on a shared 4-core Intel Xeon (2.1 GHz) cloud VM,
with 10 profiles and 3 rounds (about 15 minutes). The raw numbers are in the
tool's JSON output.

### Correctness

Every profile produced the same solution and node counts as the baseline on
every instance of all four workloads, including both `x86-64-v3` builds.

### Timing noise

`fp-contract-off` and `baseline` are byte-identical files: on x86-64's
baseline instruction set there is no fused multiply-add to contract.

Even so, their median CPU times differed by +12.2%, +4.4%, +1.6% and +4.3%
on the four workloads. A single profile also varied by up to 10% between
rounds. Single-process CPU differences below about 12% are therefore not
resolved by this run.

The 4-copy throughput is much steadier: 7634 against 7620 puzzles/s for the
identical pair.

### Single-process CPU time

Medians of 3 rounds. Percentages are against `baseline`.

| Profile | representative | heldout9 | enumerate | easy | ns/node (representative) |
|---|---|---|---|---|---|
| baseline | 3.650 s | 6.832 s | 5.805 s | 0.929 s | 725 |
| fp-contract-off (identical binary) | +12.2% | +4.4% | +1.6% | +4.3% | 814 |
| no-lto | **+90.2%** | **+70.4%** | **+108.4%** | **+81.8%** | 1379 |
| o3 | +11.6% | +6.1% | +10.1% | +3.4% | 809 |
| ipa-clone | +7.1% | +1.1% | +5.2% | +6.0% | 777 |
| inline | +9.4% | +6.8% | -1.6% | +13.2% | 793 |
| mutable-params | +6.9% | +3.0% | +1.8% | -6.3% | 775 |
| x86-64-v3 | +0.4% | -14.1% | +1.4% | +9.7% | 728 |
| x86-64-v3-fp-contract-off | -3.9% | -12.1% | +3.8% | -0.6% | 697 |
| pgo-use | +3.1% | +0.3% | +2.9% | +1.1% | 748 |

### Deterministic and static measures

| Profile | text bytes | functions | IPA clones | 4x parallel puzzles/s | instructions/node | D1 misses/node | I1 misses/node |
|---|---|---|---|---|---|---|---|
| baseline | 41453 | 52 | 9 | 7634 | 6799 | 7.3 | 0.2 |
| fp-contract-off | 41453 | 52 | 9 | 7620 | 6799 | 7.3 | 0.2 |
| no-lto | 58062 | 242 | 2 | 4312 (-44%) | 11422 (+68%) | 7.3 | 0.7 |
| o3 | 52348 | 39 | 8 | 7678 (+0.6%) | 6420 (-5.6%) | 7.3 | 0.6 |
| ipa-clone | 41153 | 51 | 9 | 7613 (-0.3%) | 6816 (+0.2%) | 7.3 | 0.3 |
| inline | 42865 | 41 | 9 | 7698 (+0.8%) | 6781 (-0.3%) | 7.3 | 0.3 |
| mutable-params | 41589 | 52 | 9 | 7857 (+2.9%) | 6852 (+0.8%) | 7.4 | 0.2 |
| x86-64-v3 | 41225 | 52 | 9 | 8438 (+10.5%) | 6377 (-6.2%) | 7.3 | 0.3 |
| x86-64-v3-fp-contract-off | 41273 | 52 | 9 | 8371 (+9.7%) | 6356 (-6.5%) | 7.3 | 0.3 |
| pgo-use | 49417 | 50 | 8 | 7924 (+3.8%) | 6521 (-4.1%) | 7.3 | 0.4 |

### Findings

- **LTO is essential.** Without it the solver needs 68% more instructions
  per node, 70–108% more CPU time and 44% more time in the parallel run.
  Cross-file inlining is the reason: 242 functions remain without LTO,
  against 52 with it.
- **The parameter defaults are visible to LTO.** In the default CLI every
  scalar parameter is folded into an immediate. Only three instructions
  still address `g_default_params`, all `lea`s that pass the object to code
  indexing its arrays (`init_puzzle_from_argv`, `run_tree_search`).
  Instance-held parameters (`mutable-params`) cost about 0.8% more
  instructions per node. Their timing difference is inside the noise band.
  This cost applies only to the tunable builds; the CLI and `native_fixed`
  keep the constant defaults. No explicit specialisation is warranted.
- **`-O3`, PGO, `-fipa-cp-clone` and the larger inlining budgets give no
  measured benefit.**
  - `-O3` executes 5.6% fewer instructions and PGO 4.1% fewer, but their
    code is 26% and 19% larger.
  - `-O3` triples the instruction-cache misses per node. Neither profile
    was faster in single-process CPU time, and their parallel throughput
    (+0.6%, +3.8%) is within a few percent of baseline.
  - `-fipa-cp-clone` and the `-O3` inlining budgets do not change the
    instruction count. LTO at `-O2` already makes 9 IPA clones.
- **`-ffp-contract=off` makes no difference on x86-64.** With
  `-march=x86-64-v3`, GCC emits 17 fused multiply-adds, which
  `-ffp-contract=off` removes. Every solution and node count is unchanged
  either way on these workloads. Contraction can still change rounding, and
  so search decisions, on FMA targets (aarch64, or `-march` builds) for
  other inputs. The work-model build keeps `-ffp-contract=off` for its
  model sum, as before.
- **`-march=x86-64-v3` is the only clear gain.** It runs 6.2% fewer
  instructions per node and gives 10.5% more parallel throughput, but the
  binary then runs only on CPUs with AVX2, BMI2 and FMA. It is not a
  portable default.
- **Data-cache behaviour does not depend on code generation.** Every
  profile has the same D1 misses per node (7.3).

### Not yet measured

- A longer paired comparison (`--workloads representative`, more rounds,
  `fp-contract-off` as the identical-binary control) would resolve the
  few-percent differences between `baseline`, `o3`, `pgo-use` and
  `x86-64-v3`.
- The Python libraries' setup and solve times (`--library`): `native_fixed`
  against `native_tunable`, with matched flags.
- An FMA target other than x86-64 (none available here).

Each of these needs approval before it runs.
