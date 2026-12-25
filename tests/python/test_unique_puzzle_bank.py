"""Small deterministic checks for the v2 puzzle-bank logic (no native solver)."""
from contextlib import redirect_stdout
import io
import unittest
from unittest.mock import patch

from skyscraper_tools.puzzle_bank import generate_unique as bank


class PuzzleBankTests(unittest.TestCase):
    def setUp(self):
        self.square = [[1, 2, 3, 4], [2, 3, 4, 1],
                       [3, 4, 1, 2], [4, 1, 2, 3]]

    def test_shared_mcmc_sampler_buffer(self):
        from skyscraper_tools.generation.generator import MCMCLatinSquareSampler
        sampler = MCMCLatinSquareSampler(4, seed=42, burn_in=1,
                                         gap=1, batch_size=10, reseed_interval=3)
        samples = [sampler.next_square().copy() for _ in range(10)]
        self.assertEqual(sampler.reseeds, 4)
        self.assertEqual(len(samples), 10)
        for square in samples:
            self.assertEqual(square.shape, (4, 4))
            for row in square:
                self.assertEqual(set(row.tolist()), {1, 2, 3, 4})
        sampler.next_square()
        self.assertEqual(sampler.reseeds, 8)

    def test_seeded_instances_are_reproducible_and_exclude_known_ones(self):
        from skyscraper_tools.generation.generator import generate_unique_instances
        from skyscraper_tools.symmetry import canonize_clue_str
        with redirect_stdout(io.StringIO()):
            first = generate_unique_instances(8, 8, 20, 10, seed=42)
            second = generate_unique_instances(8, 8, 20, 10, seed=42)
            known = {canonize_clue_str(clue) for clue in first}
            fresh = generate_unique_instances(8, 8, 20, 10, seed=42, excluded_keys=known)
        self.assertEqual(first, second)
        self.assertEqual(len(known), 8)
        self.assertFalse(known & {canonize_clue_str(clue) for clue in fresh})

    def test_d4_canonical_representative(self):
        key = bank.solution_key(self.square)
        for transformed in bank.square_symmetries(self.square):
            self.assertEqual(bank.solution_key(transformed), key)
        self.assertEqual(len(key), 16)
        self.assertEqual(set(key), {1, 2, 3, 4})

    def test_d4_does_not_identify_value_relabeling(self):
        # Rotations and reflections are geometric symmetries;
        # arbitrary height changes must not be normalized away.
        original = bank.solution_key(self.square)
        relabeled = [[5 - v for v in row] for row in self.square]
        self.assertNotEqual(original, bank.solution_key(relabeled))

    def test_variants_are_distinct_and_limited(self):
        grid = self.square
        clues = [0] * 16
        full = bank.clues_for(grid)
        cells = [0] * 16
        def verify(_binary, clue_values, grid_values, _timeout, **kwargs):
            return 1, {"nodes": sum(bool(v) for v in clue_values), "clue_checks": 3,
                       "cells_checked": 9}

        with patch.object(bank, "verify", side_effect=verify):
            variants = bank.generate_variants(
                None, "test", clues, cells, full, grid,
                {"nodes": 1, "clue_checks": 0, "cells_checked": 0},
                __import__("random").Random(123), 1, 123, 1, 4)

        # One baseline, four samples for each clue count 1..15,
        # one full clue set, four samples for each added given 1..5.
        self.assertEqual(len(variants), 1 + 4 * 15 + 1 + 4 * 5)
        self.assertEqual(sum(v["label"] == "full_clues" for v in variants), 1)
        self.assertEqual(len({
            (tuple(v["clues"]), tuple(v["givens"])) for v in variants
        }), len(variants))
        self.assertTrue(all(v["given_count"] <= 16 // 3 for v in variants))
        for name in ("nodes_visited", "main_nodes_visited", "clue_checks", "cells_checked"):
            self.assertTrue(all(name in v for v in variants))


if __name__ == "__main__":
    unittest.main()
