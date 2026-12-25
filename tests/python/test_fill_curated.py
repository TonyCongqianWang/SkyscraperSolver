"""Direct-from-minimal curated filling smoke tests."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

from skyscraper_tools.puzzle_bank.curate import LEVELS
from skyscraper_tools.puzzle_bank.fill_curated import fill_size
from skyscraper_tools.puzzle_bank.split_curated import PuzzleKeys, permute, solver_input, verify_queued
from skyscraper_tools.puzzle_bank.variants import BatchVariantSampler, VariantSource


class DirectCurationTests(unittest.TestCase):
    def test_solver_queue_keeps_order_and_cancels_pending_batches(self):
        batches = [[i] for i in range(6)]
        futures = [Mock() for _ in batches]
        for i, future in enumerate(futures):
            future.result.return_value = (i, 0)
        executor = Mock()
        executor.submit.side_effect = futures

        queued = verify_queued(executor, batches, "solver", 10, capacity=3)
        self.assertEqual(next(queued), (0, 0))
        self.assertEqual(next(queued), (1, 0))
        self.assertEqual([call.args[2] for call in executor.submit.call_args_list], batches[:5])
        queued.close()
        for future in futures[2:5]:
            future.cancel.assert_called_once_with()
        futures[5].cancel.assert_not_called()

    def test_batch_masks_keep_the_seed_and_enforce_the_cap(self):
        solution = [1, 2, 3, 4, 2, 3, 4, 1, 3, 4, 1, 2, 4, 1, 2, 3]
        base = VariantSource(solution, [4] + [0] * 15, [1] + [0] * 15)
        sampler = BatchVariantSampler([base])
        seeds, clues, givens = sampler.draw(np.random.default_rng(42), 512, 6)
        self.assertTrue(np.all(seeds == 0))
        self.assertTrue(np.all(clues[:, 0] == 4))
        self.assertTrue(np.all((clues == 0) | (clues == base.full_clues)))
        self.assertTrue(np.all(givens[:, 0] == 1))
        self.assertTrue(np.all((givens == 0) | (givens == solution)))
        self.assertEqual(set(np.count_nonzero(givens, axis=1)), set(range(1, 7)))

    def test_byte_inputs_keep_the_same_key_and_solver_format(self):
        keys = PuzzleKeys(4)
        solution = [1, 2, 3, 4, 2, 3, 4, 1, 3, 4, 1, 2, 4, 1, 2, 3]
        givens = [1, 2] + [0] * 14
        clues = [4, 3] + [0] * 14
        key = keys.key(solution, clues, givens)
        for cells, edges in keys.maps:
            self.assertEqual(keys.key(permute(solution, cells), permute(clues, edges),
                                      permute(givens, cells)), key)
        self.assertEqual(solver_input(bytes(clues)), " ".join(map(str, clues)).encode())

    def test_zero_quotas_do_not_call_solver(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            minimal = root / "minimal.json"
            minimal.write_text(json.dumps({
                "size": 4,
                "groups": [{"id": "g1", "canonical_solution": [
                    1, 2, 3, 4, 2, 3, 4, 1,
                    3, 4, 1, 2, 4, 1, 2, 3],
                    "puzzles": [{"id": "m1", "clues": [0]*16,
                                 "givens": [0]*16}]}]
            }))
            out = root / "curated.json"
            with patch("skyscraper_tools.puzzle_bank.fill_curated.verify") as verify:
                counts = fill_size(4, {k: 0 for k in LEVELS}, minimal, out,
                                   root / "unused_solver", 1, 42, 10)
                verify.assert_not_called()
            self.assertEqual(counts["very_easy"]["selected"], 0)
            self.assertTrue(out.exists())

    def test_cartesian_samples_keep_minimal_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            minimal = root / "minimal.json"
            minimal.write_text(json.dumps({
                "size": 4,
                "groups": [{"id": "g1", "canonical_solution": [
                    1, 2, 3, 4, 2, 3, 4, 1,
                    3, 4, 1, 2, 4, 1, 2, 3],
                    "puzzles": [{"id": "m1", "clues": [0]*16,
                                 "givens": [0]*16}]}]
            }))
            out = root / "curated.json"
            quota = {k: 0 for k in LEVELS}
            quota["very_easy"] = 2
            with patch("skyscraper_tools.puzzle_bank.fill_curated.verify",
                       return_value=(1, {"nodes": 1, "clue_checks": 9, "cells_checked": 30})):
                counts = fill_size(4, quota, minimal, out, None, 1, 42, 20)
            self.assertEqual(counts["very_easy"]["selected"], 2)
            entries = json.loads(out.read_text())["difficulties"]["very_easy"]
            self.assertTrue(all(v["minimal_puzzle_id"] == "m1" for v in entries))
            self.assertTrue(all(v["solution_group_id"] == "g1" for v in entries))


if __name__ == "__main__":
    unittest.main()
