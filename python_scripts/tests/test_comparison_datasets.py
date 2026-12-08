"""The default comparison datasets must exist; a missing one is an error."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'python_scripts'))
import compare_performance as comparison


class DefaultDatasetTests(unittest.TestCase):
    def test_every_size_loads_its_default_sets(self):
        for size in (7, 8, 9):
            with self.subTest(size=size):
                tasks, missing = comparison.default_validation_tasks(size)
                self.assertEqual(missing, [])
                self.assertTrue(tasks)
                for label, options, clues in tasks:
                    self.assertIn(f'Size {size}', label)
                    self.assertIn(options, ('-s 0', '-s 1'))
                    self.assertTrue(clues)
                    self.assertEqual(
                        {len(clue.split()) for clue in clues}, {4 * size})

    def test_missing_default_set_is_reported(self):
        absent = str(ROOT / 'benchmark_sets' / 'no_such_set.txt')
        with patch.object(comparison, 'PATH_S9_LVL3', absent):
            tasks, missing = comparison.default_validation_tasks(9)
        self.assertEqual(missing, [absent])
        self.assertEqual(len(tasks), 1)

    def test_main_exits_nonzero_on_missing_set(self):
        absent = str(ROOT / 'benchmark_sets' / 'no_such_set.txt')
        argv = ['compare_performance.py', '-s', '9', '-b', 'unused',
                '-t', 'unused']
        with patch.object(comparison, 'PATH_S9_LVL2', absent), \
                patch.object(sys, 'argv', argv), \
                patch.object(comparison, 'run_comparison') as run, \
                patch('sys.stderr'):
            with self.assertRaises(SystemExit) as exit_info:
                comparison.main()
        self.assertEqual(exit_info.exception.code, 1)
        run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
