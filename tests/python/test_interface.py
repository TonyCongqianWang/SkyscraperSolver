import ctypes as C
import gc
import mmap
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

from skyscraper_native import Cancellation, OutputBuffers, Solver, Status
from skyscraper_native import components
from skyscraper_native import solver as solver_module
from skyscraper_native.build import ROOT, SUFFIX, VARIANTS, build
from skyscraper_native.solver import _RAW_REALLOC, Row, _aligned_buffer, _Batch, _Buffer, _pointer
from native_helpers import (
    CHANGE, LIBRARIES, SCRATCH, cli_include_flags, cli_sources, line_arguments,
    read_cli, resizer, signature)


class InterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        SCRATCH.mkdir(exist_ok=True)
        setup = tempfile.TemporaryDirectory(dir=SCRATCH, prefix="interface_test_")
        cls.addClassCleanup(setup.cleanup)
        cls.directory = Path(setup.name)
        cls.cli = cls.directory / ("cli.exe" if os.name == "nt" else "cli")
        # Use the repository's existing runtime-override overlay only for the
        # independent CLI reference. The shared libraries never use it.
        from skyscraper_tools.benchmarking.cli_overrides import (OVERLAY_CFLAGS,
                                                                 runtime_override_source)
        overrides = cls.directory / "overrides.c"
        overrides.write_text(runtime_override_source(), encoding="utf-8")
        sources = cli_sources()
        subprocess.run([*shlex.split(os.environ.get("CC", "gcc")), "-O2", "-flto",
                        "-DWORK_INSTRUMENTED", "-DWORK_MICRO_TIMING", *OVERLAY_CFLAGS,
                        *cli_include_flags(),
                        str(overrides), *map(str, sources), "-o", str(cls.cli)], check=True)
        lines = (ROOT / "puzzle_bank/ci" / "benchmarkSet9_minimal20.txt").read_text().splitlines()
        cls.clues, cls.givens = (bytes(map(int, x.split())) for x in shlex.split(lines[0]))

    def solver(self, variant="native_fixed"):
        return Solver(variant, library_dir=LIBRARIES)

    def cli_result(self, clues, givens, limit, changes=None):
        args = [str(self.cli), "-s", str(limit), line_arguments(clues)]
        if givens is not None:
            args.append(line_arguments(givens))
        env = dict(os.environ)
        if changes:
            env.update({name: str(value) for name, value in changes.items()})
        return read_cli(subprocess.check_output(args, text=True, env=env, timeout=15))

    def test_growing_storage(self):
        s, clues = self.solver(), bytes(20)  # 161280 solutions
        for limit in (1, 2, 1024, 1025, 8192, 8193, 100000, 2**64 - 1):
            stored = min(limit, 161280)
            result = s.solve(clues, max_solutions=limit, grow=True)
            fixed = s.solve(clues, max_solutions=min(limit, 170000))
            with self.subTest(limit=limit):
                self.assertEqual(result.rows[0].stored, stored)
                self.assertEqual(signature(result.rows[0]), signature(fixed.rows[0]))
                self.assertEqual(result.rows[0].status, fixed.rows[0].status)
                self.assertEqual(result.solution_grids(0), fixed.solution_grids(0))
        self.assertIsNone(s.solve(clues, max_solutions=5000, grids=False, grow=True).grids)
        last = s.solve(clues, max_solutions=0, grow=True, domains=True)
        self.assertEqual((last.rows[0].solutions_found, last.rows[0].stored), (161280, 1))
        self.assertEqual(last.solution_grids(0), s.solve(clues, max_solutions=0).solution_grids(0))
        for wrong in ({"clues": bytes(40), "size": 5}, {"clues": b"", "size": 5},
                      {"clues": clues, "size": 5, "out": OutputBuffers(grids=bytearray(9))}):
            with self.subTest(wrong=wrong), self.assertRaisesRegex(ValueError, "grow"):
                s.solve_batch(grow=True, grids=True, **wrong)

    def test_growing_storage_records_its_size(self):
        created = []

        class Storage(solver_module._GrowingStorage):
            def __init__(self, batch, size):
                super().__init__(batch, size)
                created.append((batch, size))

        with mock.patch.object(solver_module, "_GrowingStorage", Storage):
            result = self.solver().solve(bytes(20), max_solutions=2000, grow=True)
        [(batch, size)] = created
        self.assertEqual(result.rows[0].stored, 2000)
        self.assertGreaterEqual(batch.scratch.bytes, 2000 * 81)
        self.assertGreater(batch.scratch.bytes, size)

    def test_cli_prints_the_counters_between_the_counts_and_the_grid(self):
        output = subprocess.check_output([str(self.cli), "0 0 0 0"], text=True, timeout=15)
        self.assertRegex(output, r"(?s)^Max.*\nCells checked: \d+\nWORK_COUNTERS v5 .*\n1\n$")

    def test_inspection_without_a_visibility_walk(self):
        solver = self.solver("work_tunable")
        result = solver.solve(bytes([2]) + bytes(19), max_solutions=2, work=True)
        counts = dict(zip(solver.work_names, result.work))
        self.assertGreater(counts["single_scan"], 0)
        self.assertGreater(counts["line_inspection"], 0)
        self.assertEqual(counts["constraint_check_call"], 0)
        empty = solver.solve(bytes(20), max_solutions=2, work=True)
        self.assertEqual(empty.work[solver.work_names.index("line_inspection")], 0)

    def test_reused_counters_of_invalid_rows_are_cleared(self):
        s = self.solver("work_timing_tunable")
        out = OutputBuffers(work=bytearray(b"\xff" * 8 * 2 * len(s.work_names)),
                            micro=bytearray(b"\xff" * 32 * 2 * len(s.work_names)))
        result = s.solve_batch(bytes(8) + bytes([9] * 8), size=2, work=True, micro=True, out=out)
        self.assertEqual(result.rows[1].status, Status.INVALID)
        self.assertEqual(sum(result.work[len(s.work_names):]), 0)
        self.assertEqual(sum(result.micro[4 * len(s.work_names):]), 0)
        self.assertGreater(sum(result.work), 0)

    def test_storage_that_cannot_grow(self):
        s, clues, room = self.solver(), bytes(20), 81 * 1024
        everything = bytes(s.solve(clues, max_solutions=170000).solution_grids(0))
        # Room for this many times the first 1024 solutions, and the attempts.
        for times, stored, attempts in ((0, 1024, [8, 4, 2]), (3, 2048, [8, 4, 2, 16, 8, 4]),
                                        (8, 8192, [8, 64, 32, 16])):
            sizes, address = resizer(times * room)
            with self.subTest(times=times), \
                    mock.patch("skyscraper_native.solver._RAW_REALLOC", address):
                result = s.solve(clues, max_solutions=2**64 - 1, grow=True)
                self.assertEqual([size / room for size in sizes], attempts)
                self.assertEqual(result.rows[0].status, Status.OUT_OF_MEMORY)
                self.assertEqual((result.rows[0].solutions_found, result.rows[0].stored),
                                 (stored, stored))
                self.assertEqual(result.solution_grids(0), everything[:stored * 25])
                # What fits is not affected, and neither is the next search.
                fits = s.solve(clues, max_solutions=stored, grow=True)
                self.assertEqual(fits.rows[0].status, Status.LIMIT)
        self.assertEqual(s.solve(clues, max_solutions=170000, grow=True).rows[0].status,
                         Status.COMPLETE)

    @unittest.skipUnless(sys.platform == "linux", "Requires RLIMIT_AS")
    def test_real_memory_limit_keeps_the_solutions(self):
        code = """
import re, resource
from skyscraper_native import Solver, Status
solver = Solver("native_fixed", library_dir=%r)
solver.solve(bytes(36))
used = int(re.search(r"VmSize:\\s+(\\d+)", open("/proc/self/status").read())[1]) << 10
resource.setrlimit(resource.RLIMIT_AS, (used + (50 << 20),) * 2)
result = solver.solve(bytes(36), max_solutions=10**12, grow=True)
row, grids = result.rows[0], result.solution_grids(0)
assert row.status == Status.OUT_OF_MEMORY and row.stored == row.solutions_found > 100000
assert len(grids) == 81 * row.stored and sorted(grids[-9:]) == list(range(1, 10))
""" % str(LIBRARIES)
        env = {**os.environ, "PYTHONPATH": str(ROOT / "src/python")}
        result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True,
                                text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_growing_storage_is_freed(self):
        s, freed, blocks = self.solver(), [], []
        malloc, free = solver_module._raw_malloc, solver_module._raw_free

        def record(block):
            freed.append(block)
            free(block)

        def allocate(size):
            blocks.append(malloc(size))
            return blocks[-1]

        token = Cancellation()
        token.request_stop()
        used = Cancellation()
        used._bind(lambda: None)
        with mock.patch.multiple(solver_module, _raw_malloc=allocate, _raw_free=record):
            s.solve(bytes(8), max_solutions=5000, grow=True)
            s.solve(bytes(8), max_solutions=5000, grow=True, cancellation=token)
            with self.assertRaises(ValueError):  # a token that was used before
                s.solve(bytes(8), max_solutions=5000, grow=True, cancellation=used)
            gc.collect()
            self.assertEqual((len(blocks), freed), (3, blocks))
            # The block lives as long as any view of the solutions.
            result = s.solve(bytes(20), max_solutions=5000, grow=True)
            expected = bytes(result.solution_grids(0))
            last = result.solution_grids(0)[-25:]
            del result
            gc.collect()
            self.assertEqual((len(blocks), len(freed)), (4, 3))
            self.assertEqual(last, expected[-25:])
            del last
            gc.collect()
            self.assertEqual(len(freed), 4)
        with mock.patch.object(solver_module, "_raw_malloc", return_value=None), \
                self.assertRaises(MemoryError):
            s.solve(bytes(8), max_solutions=5000, grow=True)

    def test_batch_and_standalone_parity(self):
        cases = [
            (bytes(4), None, 1),
            (bytes(8), None, 0),
            (bytes(8), bytes([1, 0, 0, 0]), 2),
            (bytes([1, 0, 1, 0, 0, 0, 0, 0]), None, 2),
            (bytes(16), None, 7),
            (self.clues, self.givens, 2),
        ]
        for clues, givens, limit in cases:
            expected, grid, counters = self.cli_result(clues, givens, limit)
            for variant in VARIANTS:
                with self.subTest(size=len(clues) // 4, limit=limit, variant=variant):
                    s = self.solver(variant)
                    size = len(clues) // 4
                    work, micro = bool(s.work_names), s.micro_ticks_per_second is not None
                    result = s.solve_batch(clues * 2, givens=None if givens is None else givens * 2,
                                           size=size, max_solutions=limit, grids=True,
                                           work=work, micro=micro, timing=True)
                    self.assertEqual(result.processed, 2)
                    for i, row in enumerate(result.rows):
                        self.assertEqual(signature(row), expected)
                        self.assertEqual(result.solution_grids(i), grid)
                        self.assertEqual(row.stored, len(grid) // (size * size))
                        self.assertEqual(row.status, Status.LIMIT if limit and expected[0] == limit
                                         else Status.COMPLETE)
                        self.assertGreater(row.setup_ns + row.solve_ns, 0)
                    if work:
                        wanted = [counters[name] for name in s.work_names]
                        self.assertEqual(list(result.work), wanted * 2)
                    else:
                        self.assertIsNone(result.work)
                    if micro:
                        self.assertEqual(s.micro_ticks_per_second, 1_000_000_000)
                        width = len(s.work_names) * 4
                        for i in range(0, width, 4):
                            calls, samples, _, volume = result.micro[i:i + 4]
                            self.assertEqual([calls, samples, volume],
                                             [result.micro[width + i + j] for j in (0, 1, 3)])
                            # Every 8th call is timed.
                            self.assertEqual(samples, calls // 8)
                            self.assertEqual(volume > 0, samples > 0)

    def test_stdin_mixed_sizes_and_invalid_then_valid(self):
        inputs = ['"0 0 0 0"', '"0 0 0 0 0 0 0 0" "1 1 0 0"',
                  f'"{line_arguments(self.clues)}" "{line_arguments(self.givens)}"',
                  '"0 0 0 0 0 0 0 0"']
        result = subprocess.run([str(self.cli), "--stdin", "-s", "2"],
                                input="\n".join(inputs) + "\n", capture_output=True,
                                text=True, timeout=15)
        self.assertEqual(result.returncode, 1, result.stderr)
        outputs = result.stdout.split("--- END_OF_INSTANCE ---\n")
        s = self.solver("work_tunable")
        for i, clues, givens in ((0, bytes(4), None), (2, self.clues, self.givens),
                                 (3, bytes(8), None)):
            output = s.solve(clues, givens=givens, max_solutions=2, work=True)
            totals, grid, work = read_cli(outputs[i])
            self.assertEqual(signature(output.rows[0]), totals)
            self.assertEqual(output.solution_grids(0), grid)
            self.assertEqual(list(output.work), [work[name] for name in s.work_names])
        self.assertIn("Grid violates puzzle rules.", result.stderr)
        self.assertNotIn("Solutions found", outputs[1])

    def test_cli_prints_the_domains(self):
        output = subprocess.check_output(
            [str(self.cli), "-s", "0", line_arguments(self.clues), line_arguments(self.givens)],
            text=True, timeout=15)
        masks = self.solver().solve(self.clues, givens=self.givens, max_solutions=0,
                                    domains=True).solution_domains(0)
        self.assertEqual(output.partition("\nDomains:\n")[2].split(), [
            "".join(str(v) if mask >> (v - 1) & 1 else "." for v in range(1, 10))
            for mask in masks])

    def test_domains(self):
        s = self.solver()
        # All size 2 grids, one that is fixed by a clue, invalid, no solution.
        clues = bytes(8) + bytes([1]) + bytes(7) + bytes([3]) + bytes(7) + bytes([1, 1]) + bytes(6)
        out = OutputBuffers(domains=bytearray(b"\xff" * 32))
        result = s.solve_batch(clues, size=2, max_solutions=0, domains=True, out=out)
        self.assertEqual([r.solutions_found for r in result.rows], [2, 1, 0, 0])
        self.assertEqual([list(result.solution_domains(i)) for i in range(4)],
                         [[3, 3, 3, 3], [2, 1, 1, 2], [0] * 4, [0] * 4])
        full = s.solve(bytes(36), max_solutions=0, domains=True, main_node_limit=1000)
        self.assertEqual(full.rows[0].status, Status.TIMEOUT)
        self.assertGreater(full.rows[0].solutions_found, 0)
        self.assertTrue(all(0 < mask < 512 for mask in full.solution_domains(0)))
        with self.assertRaises(ValueError):
            s.solve(bytes(8), max_solutions=2, domains=True)
        with self.assertRaises(ValueError):
            s.solve(bytes(8), max_solutions=0).solution_domains(0)
        with self.assertRaises(IndexError):
            result.solution_domains(4)

    def test_invalid_rows_and_buffer_reuse(self):
        s = self.solver()
        out = OutputBuffers(
            results=memoryview(bytearray([197] * (3 * C.sizeof(Row) + 32)))[16:],
            grids=memoryview(bytearray([233] * 44))[4:],
        )
        ws = s.make_workspace(2)
        result = s.solve_batch(bytes(8) + bytes([3]) + bytes(15), size=2, grids=True,
                               max_solutions=2, workspace=ws, out=out)
        self.assertEqual([r.status for r in result.rows], [Status.LIMIT, Status.INVALID, Status.LIMIT])
        self.assertEqual(result.rows[1].solutions_found, 0)
        self.assertEqual(result.rows[1].stored, 0)
        self.assertEqual(result.solution_grids(1), b"")
        self.assertEqual(bytes(out.grids.obj[:4]), bytes([233] * 4))
        self.assertEqual(bytes(out.grids[24:]), bytes([233] * 16))
        self.assertEqual(bytes(out.results.obj[:16]), bytes([197] * 16))
        self.assertEqual(bytes(out.results[3 * C.sizeof(Row):]), bytes([197] * 16))
        duplicate = s.solve(bytes(8), givens=bytes([1, 1, 0, 0]), workspace=ws)
        self.assertEqual(duplicate.rows[0].status, Status.INVALID)
        self.assertEqual(s.solve(bytes(8), workspace=ws).rows[0].status, Status.LIMIT)
        counted = s.solve_batch(bytes(8), size=2, workspace=ws, max_solutions=0)
        self.assertEqual((counted.rows[0].solutions_found, counted.rows[0].stored), (2, 1))
        self.assertIsNone(counted.grids)

    def test_input_and_output_validation(self):
        s = self.solver()
        with self.assertRaises(ValueError):
            s.solve_batch(memoryview(bytes(24)).cast("B", (3, 8)), size=3)
        with self.assertRaises(ValueError):
            s.solve_batch(memoryview(bytearray(16))[::2], size=2)
        with self.assertRaises(ValueError):
            s.solve_batch(memoryview(bytes(8)).cast("b"), size=2)
        with self.assertRaises(ValueError):
            s.solve(bytes(8), givens=bytes(9))
        with self.assertRaises(ValueError):
            s.solve(bytes(8), work=True)
        with self.assertRaises(ValueError):
            s.solve(bytes(8), micro=True)
        with self.assertRaises(ValueError):
            s.solve(bytes(8), out=OutputBuffers(results=bytes(C.sizeof(Row))))
        with self.assertRaises(ValueError):
            s.solve(bytes(8), max_solutions=2, workspace=s.make_workspace(1))
        with self.assertRaises(OverflowError):
            s.make_workspace(2**64 - 1)
        raw = _aligned_buffer(C.sizeof(Row) + 1, C.alignment(Row))
        with self.assertRaises(ValueError):
            s.solve(bytes(8), out=OutputBuffers(results=raw[1:]))
        with self.assertRaises(ValueError):
            s.solve(raw[:8], out=OutputBuffers(results=raw))
        with (self.directory / "mmap-input").open("w+b") as file:
            file.write(bytes(8))
            file.flush()
            with mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as mapping:
                self.assertEqual(s.solve(mapping).rows[0].solutions_found, 1)
        self.assertEqual(s.solve_batch(b"", size=2, grids=True).processed, 0)

    def test_c_abi_rejects_bad_descriptors_without_writing(self):
        s = self.solver()
        dll = s._library.dll
        ws = s.make_workspace(2)
        results = _aligned_buffer(C.sizeof(Row), C.alignment(Row))
        clues, grids = memoryview(bytearray(8)), memoryview(bytearray(8))
        processed = C.c_size_t(42)
        run = dll.sky_solve_batch
        args = _Batch(1, 2, 0, 2, _pointer(ws._workspace), _pointer(ws._scratch),
                      _pointer(clues), _Buffer(), _pointer(results), _pointer(grids), _Buffer(),
                      _Buffer())
        bad = [
            ("scratch", _Buffer(args.scratch.data, args.scratch.bytes - 1)),
            ("workspace", _Buffer(args.workspace.data + 1, args.workspace.bytes)),
            ("results", _Buffer(args.results.data, args.results.bytes - 1)),
            ("clues", _Buffer(None, 8)),
            ("count", C.c_size_t(-1).value),
            ("max_solutions", 2**64 - 1),
            ("size", 10),
            ("timing", 2),
            ("domains", _pointer(_aligned_buffer(8, 2))),  # has a limit
            ("resize", _RAW_REALLOC),  # has grids
        ]
        for field, value in bad:
            with self.subTest(field=field, value=value):
                invalid = _Batch.from_buffer_copy(args)
                setattr(invalid, field, value)
                self.assertEqual(run(C.byref(invalid), C.byref(processed)), -1)
                self.assertEqual(processed.value, 42)
                self.assertEqual(bytes(results), bytes(C.sizeof(Row)))
        overlap = C.cast(args.results.data, C.POINTER(C.c_size_t))
        self.assertEqual(run(C.byref(args), overlap), -1)
        self.assertEqual(run(C.byref(args), C.byref(processed)), 0)

    def test_c_abi_checks_the_domains_buffer(self):
        s = self.solver()
        ws = s.make_workspace(0)
        results = _aligned_buffer(C.sizeof(Row), C.alignment(Row))
        clues = _aligned_buffer(8, 1)
        domains = _aligned_buffer(16, 2)
        good = _pointer(domains).data
        batch = _Batch(1, 2, 0, 0, _pointer(ws._workspace), _pointer(ws._scratch),
                       _pointer(clues), _Buffer(), _pointer(results))
        processed = C.c_size_t()
        for name, buffer, wanted in (
                ("good", _Buffer(good, 8), 0), ("short", _Buffer(good, 7), -1),
                ("misaligned", _Buffer(good + 1, 8), -1), ("no data", _Buffer(None, 8), -1),
                ("overlap", _Buffer(_pointer(results).data, 8), -1)):
            with self.subTest(name):
                batch.domains = buffer
                self.assertEqual(s._library.dll.sky_solve_batch(
                    C.byref(batch), C.byref(processed)), wanted)
        self.assertEqual(list(domains[:8].cast("H")), [3] * 4)
        self.assertEqual(bytes(domains[8:]), bytes(8))

    def test_c_abi_stop_is_workspace_local(self):
        solver = self.solver()
        dll = solver._library.dll
        workspace_a = solver.make_workspace()
        workspace_b = solver.make_workspace()
        clues = _aligned_buffer(8, 1)
        results = _aligned_buffer(C.sizeof(Row), C.alignment(Row))
        processed = C.c_size_t()

        def run(workspace):
            batch = _Batch(1, 2, 0, 1, _pointer(workspace._workspace),
                           _pointer(workspace._scratch), _pointer(clues), _Buffer(),
                           _pointer(results), _Buffer(), _Buffer(), _Buffer())
            self.assertEqual(dll.sky_solve_batch(C.byref(batch), C.byref(processed)), 0)
            return processed.value, Row.from_buffer(results).status

        pointer_a = _pointer(workspace_a._workspace).data
        dll.sky_request_stop(pointer_a)
        self.assertEqual(run(workspace_a), (0, Status.UNPROCESSED))
        self.assertEqual(run(workspace_b), (1, Status.LIMIT))
        self.assertEqual(run(workspace_a), (0, Status.UNPROCESSED))
        dll.sky_clear_stop(pointer_a)
        self.assertEqual(run(workspace_a), (1, Status.LIMIT))

    def test_parameters_are_atomic_and_owned_per_solver(self):
        s = self.solver("work_tunable")
        same = self.solver("work_tunable")
        other = self.solver("work_timing_tunable")
        fixed = self.solver()
        defaults = s.get_default_parameters()
        self.assertEqual(len(defaults), fixed._library.dll.sky_parameter_count())
        self.assertEqual(defaults, fixed.get_parameters())

        def solve(solver=s, workspace=None):
            result = solver.solve(self.clues, givens=self.givens, max_solutions=2,
                                  work=True, workspace=workspace)
            return signature(result.rows[0]), bytes(result.solution_grids(0)), list(result.work)

        before = solve()
        self.assertEqual(before, solve())
        s.set_parameters(CHANGE)
        changed = solve()
        expected, grids, work = self.cli_result(self.clues, self.givens, 2, CHANGE)
        self.assertEqual(changed, (expected, grids, [work[name] for name in s.work_names]))
        self.assertNotEqual(before, changed)
        self.assertEqual(s.get_default_parameters(), defaults)
        # Another Solver of the same library keeps its own parameters, also
        # when it solves on the workspace that holds this Solver's.
        shared = s.make_workspace(2)
        self.assertEqual(solve(workspace=shared), changed)
        self.assertEqual(solve(same, shared), before)
        self.assertEqual(solve(workspace=shared), changed)
        for key, value in CHANGE.items():
            self.assertEqual(s.get_parameters()[key], value)
            self.assertEqual(s.build_info()["parameters"][key], value)
            self.assertEqual(same.get_parameters()[key], defaults[key])
            self.assertEqual(other.get_parameters()[key], defaults[key])
        for name, value in (("SEL_FAILURE_WEIGHT_S9", float("nan")),
                            ("SEL_FAILURE_WEIGHT_LE7", -0.1),
                            ("SEL_FAILURE_WEIGHT_S8", 2e9),
                            ("UNKNOWN", 0)):
            with self.assertRaises((ValueError, KeyError)):
                s.set_parameters({"SEL_FAILURE_WEIGHT_S9": 0.7, name: value})
            self.assertEqual(solve(), changed)
        same.set_parameters(CHANGE)
        self.assertEqual(solve(same), changed)
        with self.assertRaises(ValueError):
            fixed.set_parameters(CHANGE)
        with self.assertRaises(ValueError):
            fixed.reset_parameters()
        s.reset_parameters()
        self.assertEqual(s.get_parameters(), defaults)
        self.assertEqual(solve(), before)
        self.assertEqual(solve(same), changed)

    def test_c_abi_parameters_are_workspace_local(self):
        s = self.solver("native_tunable")
        dll = s._library.dll
        a, b = s.make_workspace(), s.make_workspace()
        count = dll.sky_parameter_count()
        index = s._library.parameters["SEL_FAILURE_WEIGHT_S9"][0]
        values = (C.c_double * count)(*(dll.sky_parameter_default(i) for i in range(count)))
        self.assertEqual(dll.sky_check_parameters(values, count), 0)
        self.assertEqual(dll.sky_check_parameters(values, count - 1), -1)
        values[index] = 0.75
        self.assertEqual(dll.sky_set_parameters(a._address, values, count), 0)
        self.assertEqual(dll.sky_parameter_value(a._address, index), 0.75)
        self.assertEqual(dll.sky_parameter_value(b._address, index),
                         dll.sky_parameter_default(index))
        values[index] = float("nan")
        self.assertEqual(dll.sky_check_parameters(values, count), -1)
        self.assertEqual(dll.sky_set_parameters(a._address, values, count), -1)
        self.assertEqual(dll.sky_parameter_value(a._address, index), 0.75)
        self.assertEqual(dll.sky_reset_parameters(a._address), 0)
        self.assertEqual(dll.sky_parameter_value(a._address, index),
                         dll.sky_parameter_default(index))
        fixed = self.solver()._library.dll
        self.assertEqual(fixed.sky_reset_parameters(self.solver().make_workspace()._address), -1)

    def test_defaults_come_from_the_registry(self):
        from skyscraper_native.param_metadata import COMPILED_DEFAULTS
        s = self.solver("native_tunable")
        self.assertEqual(s.get_default_parameters(), COMPILED_DEFAULTS)
        self.assertEqual(self.solver().get_parameters(), COMPILED_DEFAULTS)

    def test_lazy_parameter_mapping_can_read_parameters(self):
        subprocess.run([sys.executable, "-c", """
from collections.abc import Mapping
import sys

from skyscraper_native import Solver

solver = Solver("native_tunable", library_dir=sys.argv[1])
name = "SEL_FAILURE_WEIGHT_S9"
original = solver.get_parameters()[name]

class ParameterUpdate(Mapping):
    def __iter__(self):
        return iter((name,))

    def __len__(self):
        return 1

    def __getitem__(self, key):
        return solver.get_parameters()[key] / 2

solver.set_parameters(ParameterUpdate())
assert solver.get_parameters()[name] == original / 2
""", str(LIBRARIES)], cwd=ROOT, check=True, timeout=15)

    def test_environment_is_ignored(self):
        env = dict(os.environ)
        env.update({"SOLVER_MAIN_NODE_LIMIT": "1",
                    "SEL_FAILURE_WEIGHT_S9": "0.3"})
        subprocess.run([sys.executable, "-c", """
from skyscraper_native import Solver, Status
import sys
solver = Solver("native_tunable", library_dir=sys.argv[1])
assert solver.get_parameters()["SEL_FAILURE_WEIGHT_S9"] != 0.3
assert solver.solve(bytes(8), max_solutions=0).rows[0].status == Status.COMPLETE
""", str(LIBRARIES)], cwd=ROOT, env=env, check=True, timeout=15)

    def test_thread_cancellation_and_batch_reuse(self):
        s = self.solver("work_tunable")
        early = Cancellation()
        early.request_stop()
        cancelled = s.solve(bytes(8), cancellation=early)
        self.assertEqual(cancelled.processed, 0)
        self.assertEqual(cancelled.rows[0].status, Status.UNPROCESSED)
        with self.assertRaises(ValueError):
            s.solve(bytes(8), cancellation=early)

        # Warm the size-9 workspace. Exhaustive enumeration of the empty
        # board cannot finish before this timer, even on a fast machine.
        self.assertEqual(s.solve(bytes(36)).rows[0].status, Status.LIMIT)
        token = Cancellation()
        timer = threading.Timer(0.06, token.request_stop)
        timer.start()
        try:
            result = s.solve_batch(bytes(72), size=9, work=True, max_solutions=0,
                                   grids=True, cancellation=token)
        finally:
            timer.join()
        self.assertEqual(result.processed, 1)
        self.assertEqual([r.status for r in result.rows], [Status.CANCELLED, Status.UNPROCESSED])
        self.assertGreater(result.rows[0].nodes, 0)
        # Without clues there is nothing to check.
        self.assertEqual(result.rows[0].clue_checks, 0)
        self.assertEqual(result.rows[0].cells_checked, 0)
        self.assertEqual(result.rows[0].stored, min(result.rows[0].solutions_found, 1))
        token.request_stop()
        self.assertFalse(s.request_stop())
        self.assertEqual(s.solve(bytes(8)).rows[0].status, Status.LIMIT)

    def test_no_c_source_reads_the_environment(self):
        pattern = re.compile(r"\b(?:secure_getenv|getenv|environ|_environ)\b")
        sources = [*ROOT.glob("src/c/**/*.[ch]"), *ROOT.glob("include/**/*.h"),
                   *ROOT.glob("src/python/**/*.c"), *ROOT.glob("tests/c/**/*.[ch]")]
        self.assertTrue(sources)
        self.assertEqual(sorted(str(path.relative_to(ROOT)) for path in sources
                                if pattern.search(path.read_text(encoding="utf-8"))), [])

    @unittest.skipUnless(shutil.which("nm"), "nm required")
    def test_libraries_import_no_allocator_exit_environment_or_output(self):
        # Static evidence covering every code path: under -flto the runtime
        # guard below cannot see allocator calls (see allocator_guard.c).
        forbidden = {"malloc", "calloc", "realloc", "free", "aligned_alloc",
                     "posix_memalign", "memalign", "valloc", "pvalloc", "strdup",
                     "strndup", "reallocarray", "exit", "_exit", "_Exit",
                     "quick_exit", "abort",
                     # Nothing in the libraries may consult the environment.
                     "getenv", "secure_getenv", "__secure_getenv", "environ",
                     "__environ", "_environ",
                     # ... or print: console output belongs to the CLI.
                     "printf", "__printf_chk", "fprintf", "__fprintf_chk",
                     "vprintf", "vfprintf", "puts", "fputs", "putchar", "fputc",
                     "putc", "fwrite", "fflush", "perror", "write", "stdout",
                     "stderr"}
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                library = LIBRARIES / (variant + SUFFIX)
                with open(library, "rb") as handle:
                    if handle.read(4) != b"\x7fELF":
                        self.skipTest("ELF dynamic symbol table required")
                imported = subprocess.check_output(
                    ["nm", "-D", "--undefined-only", str(library)], text=True)
                names = {line.split()[-1].split("@")[0]
                         for line in imported.splitlines() if line.strip()}
                self.assertTrue(names, "nm output not parsed")
                self.assertFalse(forbidden & names, imported)

    @unittest.skipUnless(sys.platform.startswith("linux") and shutil.which("nm"),
                         "ELF linker wrapping and nm required")
    def test_allocator_guard_and_fixed_symbols(self):
        # Runtime fault injection through the wrapped clock_gettime. The
        # allocator wraps only turn a new allocator reference into a link
        # error; test_libraries_import_no_allocator_or_exit is the real check.
        directory = self.directory / "guarded"
        names = ("malloc", "calloc", "realloc", "free", "aligned_alloc",
                 "posix_memalign", "strdup", "clock_gettime")
        build(directory, cc=os.environ.get("CC", "gcc"), extra_cflags=("-finstrument-functions",),
              extra_sources=(ROOT / "tests" / "c" / "allocator_guard.c",),
              extra_ldflags=tuple(f"-Wl,--wrap={name}" for name in names))
        subprocess.run([sys.executable, str(Path(__file__).with_name("guard_smoke.py")),
                        str(directory)], cwd=ROOT, check=True, timeout=15)
        fixed = LIBRARIES / ("native_fixed" + SUFFIX)
        exported = subprocess.check_output(["nm", "-D", "--defined-only", str(fixed)], text=True)
        self.assertTrue(all(line.split()[-1].startswith("sky_") for line in exported.splitlines()))
        # The fixed variant has no replaceable configuration: its only
        # parameter object is the read-only default.
        defined = subprocess.check_output(["nm", "--defined-only", str(fixed)], text=True)
        for line in defined.splitlines():
            _, kind, name = line.split()
            self.assertFalse(name.startswith("g_active_params"))
            if name.startswith("g_default_params"):
                self.assertEqual(kind.lower(), "r")


if __name__ == "__main__":
    unittest.main()
