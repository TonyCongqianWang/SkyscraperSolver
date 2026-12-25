"""Work calibration on the real Python interface with tiny generated databases.

Skips when the interface libraries are not built (python -m skyscraper_native.build).
The controlled C microbenchmark is replaced by an empty result to keep the
tests fast; it has its own test in test_work_micro_verification.
"""
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from skyscraper_native.runner import InterfaceRunner

from calibration_fixtures import make_tiny_databases, missing_libraries

import skyscraper_tools.calibration.calibrate_work as cal

EMPTY_CONTROLLED = {"rounds": 0, "raw_measurements": [], "sections": {}, "attempts": []}


def setUpModule():
    missing = missing_libraries()
    if missing:
        raise unittest.SkipTest("interface libraries not built: " + ", ".join(missing)
                                + " (python -m skyscraper_native.build)")
    global DATA, _DATA_DIR
    _DATA_DIR = tempfile.TemporaryDirectory(prefix="calibration_db_")
    DATA = make_tiny_databases(_DATA_DIR.name)


def tearDownModule():
    if "_DATA_DIR" in globals():
        _DATA_DIR.cleanup()


def calibrate(output, *extra):
    argv = ["--data-dir", str(DATA), "--sizes", "7", "8", "--puzzles-per-size", "10",
            "--seed", "5", "--workers", "0", "--output", str(output),
            "--row-timeout-size7", "1", "--row-timeout-size8", "1",
            "--micro-repeats", "1000", "--micro-max-repeats", "1000", "--micro-rounds", "3",
            *extra]
    with patch("skyscraper_tools.calibration.work_micro_probe.controlled_microbench", return_value=EMPTY_CONTROLLED), \
            redirect_stdout(io.StringIO()):
        return cal.main(argv)


def journal_keys(path):
    return [cal.journal_key(json.loads(line)) for line in path.read_text().splitlines()]


class EndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = Path(tempfile.mkdtemp(prefix="calibration_e2e_"))
        cls.output = cls.folder / "cal.json"
        cls.payload = calibrate(cls.output, "--micro-puzzles-per-size", "3")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.folder, ignore_errors=True)

    def test_outputs_and_model_load(self):
        from skyscraper_tools.tuning.tuning_work_runtime import load_model
        from skyscraper_tools.calibration.work_model_export import FORMAT, FORMAT_VERSION
        for suffix in (".json", ".raw.jsonl", ".raw.build.json", ".model.json",
                       ".collinearity.json", ".micro.json"):
            self.assertTrue(self.output.with_suffix(suffix).is_file(), suffix)
        path = self.output.with_suffix(".model.json")
        model = json.loads(path.read_text())
        # Everything load_model checks besides the allocation status.
        self.assertEqual((model["format"], model["format_version"], model["fit"],
                          model["counter_schema"]), (FORMAT, FORMAT_VERSION, "pooled", "v4"))
        self.assertEqual(set(model["seconds_per_count"]), set(cal.COUNTER_NAMES))
        for name, value in model["seconds_per_count"].items():
            if value is None:
                self.assertIn(name, model["unresolved_counters"])
            else:
                self.assertGreaterEqual(value, 0.0)
        if model["usable_for_tuning"]:
            loaded, digest = load_model(path)
            self.assertEqual(len(digest), 64)
        else:
            # Tiny data merges counters that the (here empty) controlled
            # microbenchmark cannot split, so tuning must refuse the model.
            self.assertTrue(model["unresolved_groups"])
            with self.assertRaisesRegex(ValueError, "Unresolved"):
                load_model(path)
        # Data, seed, build and objective are recorded.
        self.assertEqual(model["calibration_seed"], "5")
        self.assertEqual(model["max_solutions"], 2)
        self.assertEqual(set(model["puzzle_databases"]), {"le7", "s8"})
        for identity in model["puzzle_databases"].values():
            self.assertEqual(len(identity["sha256"]), 64)
            self.assertEqual(identity["seed"], 11)
        self.assertEqual(set(model["build_info"]),
                         {"native_tunable", "work_tunable", "work_timing_tunable"})
        self.assertEqual(model["calibration_sizes"], [7, 8])
        # The budgets of the run, so that refresh and benchmark reuse them.
        self.assertEqual(model["calibration_row_timeouts_by_size"], {"7": 1.0, "8": 1.0})
        self.assertEqual(model["calibration_native_repeats"], 2)
        self.assertEqual(model["excluded_timeouts"]["total_puzzles"],
                         self.payload["sample_counts"]["excluded_timeouts"]["total_puzzles"])

    def test_rows_pair_counters_with_native_timings(self):
        rows = self.payload["samples"]
        provenance = self.payload["provenance"]
        self.assertEqual(provenance["max_solutions"], 2)
        self.assertEqual(provenance["seed"], 5)
        self.assertIn("native_tunable", provenance["build_info"])
        excluded = self.payload["sample_counts"]["excluded_timeouts"]["total_puzzles"]
        self.assertEqual(len(rows), 2 * (20 - excluded))
        self.assertEqual({row["counter_source"] for row in rows}, {"micro", "work"})
        by_puzzle = {}
        for row in rows:
            self.assertTrue(row["complete"])
            self.assertEqual(len(row["native_times_seconds"]), 2)
            self.assertTrue(all(t > 0 for t in row["native_times_seconds"]))
            self.assertEqual(set(row["counters"]), set(cal.COUNTER_NAMES))
            by_puzzle.setdefault(row["identity"], []).append(row)
        for pair in by_puzzle.values():
            # One antithetic pair per puzzle; one member is section-timed.
            self.assertEqual(sorted(r["configuration"].rsplit("_", 1)[1] for r in pair),
                             ["minus", "plus"])
            self.assertEqual(sorted(r["counter_source"] for r in pair), ["micro", "work"])
        events = [json.loads(line) for line in
                  self.output.with_suffix(".raw.jsonl").read_text().splitlines()]
        natives = [e for e in events if e["kind"] == "native"]
        self.assertTrue(any(e["warmup_ns"] is not None for e in natives))
        # ABBA: repeat 0 runs plus first, repeat 1 runs minus first.
        order = [(e["repeat"], e["configuration"].rsplit("_", 1)[1]) for e in natives
                 if e["identity"] == rows[0]["identity"]]
        self.assertEqual(order, [(0, "plus"), (0, "minus"), (1, "minus"), (1, "plus")])

    def test_holdout_is_square_level_and_reconstructable(self):
        from skyscraper_tools.calibration.benchmark_work_calibration import reconstruct_calibration
        rows = self.payload["samples"]
        train = {row["square_key"] for row in rows if row["split"] == "train"}
        heldout = {row["square_key"] for row in rows if row["split"] == "validation"}
        self.assertTrue(train and heldout)
        self.assertFalse(train & heldout)
        model = json.loads(self.output.with_suffix(".model.json").read_text())
        databases = cal.open_databases(DATA, (7, 8))
        try:
            sample = reconstruct_calibration(model, databases)
        finally:
            cal.close_databases(databases)
        rebuilt = {(p["database"], p["square"], p["mask"]) for p in sample["train"]}
        measured = {(r["database"], r["square"], r["mask"])
                    for r in rows if r["split"] == "train"}
        self.assertLessEqual(measured, rebuilt)  # minus timed-out puzzles
        self.assertEqual(sample["configurations"], self.payload["provenance"]["configurations"])

    def test_micro_verification_uses_val_split(self):
        report = json.loads(self.output.with_suffix(".micro.json").read_text())
        self.assertEqual(report["data_split"], "val")
        self.assertIn(report["status"], ("complete", "completed_with_unresolved_allocation"))
        self.assertEqual(sum(report["puzzle_counts_by_size"].values())
                         + sum(report["timeouts_excluded_by_size"].values()), 6)

    def test_compact_refresh_regenerates_training_counters(self):
        target = self.folder / "refreshed.model.json"
        argv = ["--micro-only", str(self.output.with_suffix(".model.json")),
                "--data-dir", str(DATA), "--workers", "0", "--model-output", str(target),
                "--micro-repeats", "1000", "--micro-max-repeats", "1000",
                "--micro-rounds", "3"]
        with patch("skyscraper_tools.calibration.work_calibration_refresh.controlled_microbench",
                   return_value=EMPTY_CONTROLLED), redirect_stdout(io.StringIO()) as out:
            cal.main(argv)
        self.assertIn("Regenerated", out.getvalue())
        # The model's recorded budgets (1 s here), not DEFAULT_ROW_TIMEOUTS.
        self.assertIn("Row timeouts: {5: 2.0, 6: 2.0, 7: 1.0, 8: 1.0, 9: 5.0}", out.getvalue())
        refreshed = json.loads(target.read_text())
        self.assertEqual(refreshed["allocation_training_basis"],
                         "regenerated_counter_observations")


class ResumeTests(unittest.TestCase):
    def test_resume_completes_a_cut_journal_and_reuses_every_row(self):
        from skyscraper_native.runner import InterfaceRunner
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "cal.json"
            options = ("--no-micro-verify", "--sizes", "7")
            first = calibrate(output, *options)
            raw = output.with_suffix(".raw.jsonl")
            full = raw.read_text().splitlines()
            keys = journal_keys(raw)
            self.assertEqual(len(keys), len(set(keys)))
            # Cut mid-line, as an interrupted write would.
            raw.write_text("\n".join(full[:len(full) // 2]) + "\n" + full[len(full) // 2][:20])
            second = calibrate(output, "--resume", *options)
            self.assertEqual(raw.read_text().splitlines()[:len(full) // 2],
                             full[:len(full) // 2])
            self.assertEqual(sorted(journal_keys(raw)), sorted(keys))
            self.assertEqual([r["counters"] for r in first["samples"]],
                             [r["counters"] for r in second["samples"]])
            # A complete journal resumes without a single solver call.
            with patch.object(InterfaceRunner, "run", side_effect=AssertionError("ran")):
                third = calibrate(output, "--resume", *options)
            self.assertEqual([r["native_times_seconds"] for r in second["samples"]],
                             [r["native_times_seconds"] for r in third["samples"]])

    def test_resume_ignores_hostname_and_kernel(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "cal.json"
            options = ("--no-micro-verify", "--sizes", "7", "--puzzles-per-size", "2")
            calibrate(output, *options)
            with patch("platform.node", return_value="another-host"), \
                    patch("platform.platform", return_value="Linux-0.0.1-other-kernel"), \
                    patch("platform.release", return_value="0.0.1"):
                calibrate(output, "--resume", *options)
            manifest = json.loads(output.with_suffix(".raw.build.json").read_text())
            self.assertEqual(set(manifest["machine"]),
                             {"cpu_model", "logical_cpus", "architecture", "system"})
            with patch("skyscraper_tools.calibration.calibrate_work.cpu_model", return_value="Another CPU"):
                with self.assertRaisesRegex(ValueError, "manifest mismatch.*machine"):
                    calibrate(output, "--resume", *options)

    def test_resume_rejects_other_options_and_unbound_journals(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "cal.json"
            calibrate(output, "--no-micro-verify", "--sizes", "7")
            with self.assertRaisesRegex(ValueError, "manifest mismatch"):
                calibrate(output, "--no-micro-verify", "--sizes", "7", "--resume",
                          "--native-repeats", "3")
            with self.assertRaises(FileExistsError):
                calibrate(output, "--no-micro-verify", "--sizes", "7")
            output.with_suffix(".raw.build.json").unlink()
            with self.assertRaisesRegex(ValueError, "no manifest"):
                calibrate(output, "--no-micro-verify", "--sizes", "7", "--resume")


class SplitTests(unittest.TestCase):
    def test_masks_of_a_square_stay_on_one_side(self):
        databases = cal.open_databases(DATA, (8,))
        try:
            puzzles, arrays = cal.sample_puzzles(databases, (8,), 40, seed=3)
            again, _ = cal.sample_puzzles(databases, (8,), 40, seed=3)
        finally:
            cal.close_databases(databases)
        self.assertEqual(puzzles, again)
        self.assertEqual(arrays[8][0].shape, (40, 32))
        squares = {}
        for puzzle in puzzles:
            squares.setdefault(puzzle["square_key"], set()).add(puzzle["mask"])
        self.assertTrue(any(len(masks) > 1 for masks in squares.values()))
        heldout = cal.holdout_squares(puzzles, 0.25, seed=9)
        self.assertEqual(heldout, cal.holdout_squares(puzzles, 0.25, seed=9))
        self.assertTrue(0 < len(heldout) < len(squares))
        rows = [dict(p, configuration=c) for p in puzzles for c in ("plus", "minus")]
        train, validation = cal.split(rows, 0.25, 9)
        self.assertFalse({r["square_key"] for r in train}
                         & {r["square_key"] for r in validation})
        self.assertEqual({r["square_key"] for r in validation}, heldout)


class TimeoutTests(unittest.TestCase):
    def measure(self, row_timeout, size=8, count=24, workers=0):
        databases = cal.open_databases(DATA, (size,))
        try:
            puzzles, arrays = cal.sample_puzzles(databases, (size,), count, seed=4)
        finally:
            cal.close_databases(databases)
        blocks = cal.make_blocks(puzzles, 4)
        configs = cal.variants(blocks, True, 4)
        timed = cal.section_timing_schedule(blocks, configs, True, 4)
        options = {"max_solutions": 2, "native_repeats": 2,
                   "row_timeouts": {**cal.DEFAULT_ROW_TIMEOUTS, size: row_timeout}}
        journal = cal.Journal()
        events = []
        journal.record = events.extend
        with cal.CalibrationRunners(workers) as runners:
            rows, exclusions = cal.measure(blocks, configs, arrays, runners, options,
                                           journal, timed)
        return puzzles, rows, exclusions, events

    def test_timeouts_exclude_every_configuration_and_are_counted(self):
        run = InterfaceRunner.run  # a node limit stands in for the timeout

        def limited(runner, *args, **options):
            return run(runner, *args, **{**options, "main_node_limit": 2})

        with patch.object(InterfaceRunner, "run", limited):
            puzzles, rows, exclusions, events = self.measure(1.0)
        self.assertTrue(exclusions)
        excluded = {e["identity"] for e in exclusions}
        timed_out = {e["identity"] for e in events if e["status"] == "TIMEOUT"}
        self.assertEqual(excluded, timed_out)
        self.assertFalse(excluded & {row["identity"] for row in rows})
        for identity in {row["identity"] for row in rows}:
            self.assertEqual(sum(row["identity"] == identity for row in rows), 2)
        for exclusion in exclusions:
            if exclusion["reason"] == "counter_timeout":
                self.assertFalse([e for e in events if e["identity"] == exclusion["identity"]
                                  and e["kind"] == "native"])
        summary = cal.summarize_exclusions(exclusions, (8,), 2)
        self.assertEqual(summary["8"]["puzzles"], len(exclusions))
        self.assertEqual(summary["8"]["observations"], 2 * len(exclusions))
        self.assertEqual(len(rows) // 2 + len(exclusions), len(puzzles))

    def test_generous_budget_keeps_every_puzzle(self):
        puzzles, rows, exclusions, _ = self.measure(5.0, size=7, count=12, workers=1)
        self.assertEqual(exclusions, [])
        self.assertEqual(len(rows), 2 * len(puzzles))


class FakeResult:
    def __init__(self, count, statuses, work=False):
        self.status = np.array(statuses, np.uint32)
        self.solutions_found = np.ones(count, np.uint64)
        self.nodes = np.full(count, 10, np.uint64)
        self.clue_checks = np.full(count, 30, np.uint64)
        self.cells_checked = np.full(count, 90, np.uint64)
        self.worker = np.zeros(count, np.int32)
        self.setup_ns = np.full(count, 1000, np.uint64)
        self.solve_ns = np.full(count, 9000, np.uint64)
        self.work = np.ones((count, len(cal.COUNTER_NAMES)), np.uint64) if work else None
        self.micro = None
        self.micro_ticks_per_second = None
        self.cancelled = False


class FakeRunner:
    """Native rows of one puzzle time out in one configuration and repeat."""

    workers = 1

    def __init__(self, kind, victim, config, repeat):
        self.kind, self.victim, self.config, self.repeat = kind, victim, config, repeat
        self.calls = []
        self.primers = 0

    def run(self, clues, *, givens=None, parameters=None, **options):
        count = len(clues)
        if not clues.any():  # the native primer's trivial puzzle
            self.primers += 1
            return FakeResult(count, [2] * count)
        self.calls.append(parameters)
        statuses = [2] * count
        if self.kind == "native":
            repeat = sum(1 for p in self.calls if p == parameters) - 1
            if parameters == self.config and repeat == self.repeat:
                statuses = [6 if bytes(row) == self.victim else 2 for row in clues]
        return FakeResult(count, statuses, work=self.kind != "native")


class NativeTimeoutTests(unittest.TestCase):
    def test_native_timeout_in_one_configuration_excludes_the_puzzle(self):
        clues = np.arange(3 * 28, dtype=np.uint8).reshape(3, 28) % 8
        givens = np.zeros((3, 49), np.uint8)
        puzzles = [{"database": "le7", "size": 7, "square": i, "mask": 0, "index": i,
                    "identity": f"le7:{i}:0", "square_key": f"le7:{i}",
                    "clues": "", "givens": ""} for i in range(3)]
        block = {"name": "s7_b00000", "size": 7, "puzzles": puzzles}
        configs = cal.variants([block], True, 1)
        minus = configs[1]["parameters"]
        runners = {"work": FakeRunner("work", None, None, None),
                   "native": FakeRunner("native", bytes(clues[1]), minus, 1)}
        options = {"max_solutions": 2, "native_repeats": 2, "row_timeouts": cal.DEFAULT_ROW_TIMEOUTS}
        rows, exclusions = cal.measure_block(block, configs, {7: (clues, givens)},
                                             runners, options, cal.Journal())
        self.assertEqual([e["identity"] for e in exclusions], ["le7:1:0"])
        self.assertEqual(exclusions[0]["reason"], "native_timeout")
        self.assertEqual(exclusions[0]["repeat"], 1)
        # One primer per native call: 2 configurations x 2 repeats.
        self.assertEqual(runners["native"].primers, 4)
        self.assertEqual(runners["work"].primers, 0)
        self.assertEqual(sorted({r["identity"] for r in rows}), ["le7:0:0", "le7:2:0"])
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r["runtime_median_seconds"] == 1e-5 for r in rows))



class NativePrimerTests(unittest.TestCase):
    """The parameter-change rebuild of the depth-schedule tables (inside
    setup_ns) must not land on the first timed row after a configuration
    switch."""

    def sample(self, size, count, seed=6):
        databases = cal.open_databases(DATA, (size,))
        try:
            return cal.sample_puzzles(databases, (size,), count, seed=seed)
        finally:
            cal.close_databases(databases)

    def test_first_timed_row_after_a_switch_is_not_an_outlier(self):
        puzzles, arrays = self.sample(9, 8)
        blocks = cal.make_blocks(puzzles, 4)
        configs = cal.variants(blocks, True, 6)
        options = {"max_solutions": 2, "native_repeats": 2,
                   "row_timeouts": dict(cal.DEFAULT_ROW_TIMEOUTS)}
        calls = []
        journal = cal.Journal()
        journal.record = calls.append
        # No same-row warm-ups, as for rows above WARMUP_MAX_NODES: only the
        # primer can absorb the rebuild.
        with patch.object(cal, "WARMUP_MAX_NODES", -1), \
                cal.CalibrationRunners(0, micro=False) as runners:
            rows, exclusions = cal.measure(blocks, configs, arrays, runners, options,
                                           journal)
        self.assertEqual(exclusions, [])
        natives = [events for events in calls if events[0]["kind"] == "native"]
        self.assertEqual(len(natives), 2 * 2 * 2)  # blocks x configurations x repeats
        first = [events[0]["setup_ns"] for events in natives]
        later = sorted(event["setup_ns"] for events in natives for event in events[1:])
        typical = later[len(later) // 2]
        # The rebuild costs about 0.75 ms at size 9; a setup is ~10 us.
        limit = max(150_000, 10 * typical)
        self.assertLess(max(first), limit, (first, typical))

    def test_primer_reaches_every_worker_with_the_call_parameters(self):
        configs = cal.variants(cal.make_blocks(self.sample(7, 1)[0], 1), True, 2)
        common = {"max_solutions": 2, "parameters": configs[0]["parameters"],
                  "row_timeout": 1.0}
        from skyscraper_native.runner import InterfaceRunner
        with InterfaceRunner("native_tunable", workers=2) as runner:
            result = cal.prime_native(runner, 7, common)
            self.assertEqual(set(result.worker.tolist()), {0, 1})
            self.assertEqual(set(result.nodes.tolist()), {1})
            updates = [stats["parameter_updates"] for stats in runner.worker_stats()]
            self.assertEqual(updates, [1, 1])
            # The timed rows that follow do not change the parameters again.
            puzzles, arrays = self.sample(7, 4)
            runner.run(arrays[7][0], givens=arrays[7][1], timing=True, **common)
            self.assertEqual([stats["parameter_updates"] for stats in runner.worker_stats()],
                             [1, 1])


class RunnerSelectionTests(unittest.TestCase):
    def test_micro_rows_start_only_the_micro_runner(self):
        from skyscraper_tools.calibration import work_micro_probe
        started = []
        real = cal.CalibrationRunners

        def spy(*args, **kwargs):
            runners = real(*args, **kwargs)
            started.append(sorted(runners.runners))
            return runners

        databases = cal.open_databases(DATA, (7,))
        try:
            with patch.object(work_micro_probe, "CalibrationRunners", side_effect=spy):
                rows, timeouts = work_micro_probe.measure_micro_rows(
                    databases, (7,), 2, 1, workers=0)
        finally:
            cal.close_databases(databases)
        self.assertEqual(started, [["micro"]])
        self.assertEqual(len(rows) + timeouts["7"], 2)


def resolved_allocation(model, training_rows, benchmark, section_summary):
    """Stand-in for allocate_merged_coefficients that resolves every merged
    group by giving each member the group coefficient (an exact split)."""
    coefficients = model["seconds_per_count"]
    groups = model["collinearity"]["groups"]
    weights = {member: coefficients[group["name"]]
               for group in groups for member in group["members"]}
    return {
        "method": "test_resolved_allocation", "seconds_per_count": weights,
        "groups": [{"group": group["name"], "members": group["members"],
                    "status": "resolved",
                    "merged_seconds_per_count": coefficients[group["name"]],
                    "seconds_per_original_count": {
                        member: coefficients[group["name"]] for member in group["members"]},
                    "member_cost_ratios": dict.fromkeys(group["members"], 1.0),
                    "normalization": "training_total_contribution",
                    "max_abs_training_prediction_drift_seconds": 0.0,
                    "timing_evidence": []}
                   for group in groups if len(group["members"]) > 1],
        "unresolved_groups": [], "warnings": [],
        "all_merged_groups_resolved": True, "prediction_drift_complete": True,
    }


class ResolvedAllocationTests(unittest.TestCase):
    def test_resolved_model_loads_for_tuning_and_in_the_runner(self):
        from skyscraper_native.runner import InterfaceRunner
        from skyscraper_tools.tuning.tuning_work_runtime import load_model
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "cal.json"
            with patch("skyscraper_tools.calibration.work_micro_constraints.allocate_merged_coefficients",
                       side_effect=resolved_allocation):
                calibrate(output, "--no-micro-verify", "--sizes", "7",
                          "--puzzles-per-size", "6")
            path = output.with_suffix(".model.json")
            model = json.loads(path.read_text())
            self.assertTrue(model["usable_for_tuning"])
            self.assertEqual(model["status"], "complete")
            self.assertEqual(model["unresolved_counters"], [])
            loaded, digest = load_model(path)
            self.assertEqual(set(loaded["seconds_per_count"]), set(cal.COUNTER_NAMES))
            with InterfaceRunner("work_tunable", workers=0) as runner:
                self.assertEqual(runner.set_work_model(path), digest)
                self.assertEqual(runner.work_model_sha256, digest)


if __name__ == "__main__":
    unittest.main()
