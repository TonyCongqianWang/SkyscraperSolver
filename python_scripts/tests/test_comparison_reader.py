"""Chunked stdin-mode reader: instance boundaries, leftovers, timeouts, EOF."""
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'python_scripts'))
from comparison_measurements import read_instance
import spsa_tune as tuning

END = '--- END_OF_INSTANCE ---\n'


class FakeProcess:
    """Only what read_instance touches: an unbuffered readable stdout."""

    def __init__(self):
        read_fd, self.write_fd = os.pipe()
        self.stdout = os.fdopen(read_fd, 'rb', buffering=0)

    def write(self, text):
        os.write(self.write_fd, text.encode())

    def close_writer(self):
        if self.write_fd is not None:
            os.close(self.write_fd)
            self.write_fd = None

    def close(self):
        self.close_writer()
        self.stdout.close()


class ChunkedReaderTests(unittest.TestCase):
    def setUp(self):
        self.proc = FakeProcess()
        self.addCleanup(self.proc.close)

    def test_two_instances_in_one_chunk_are_split_at_the_marker(self):
        self.proc.write('Nodes visited: 1\n' + END + 'Nodes visited: 2\n' + END)
        first, status = read_instance(self.proc, 1.0)
        self.assertEqual(status, 'ok')
        self.assertEqual(first, ['Nodes visited: 1\n', END])
        second, status = read_instance(self.proc, 1.0)
        self.assertEqual(status, 'ok')
        self.assertEqual(second, ['Nodes visited: 2\n', END])

    def test_marker_split_across_writes_waits_for_the_full_line(self):
        self.proc.write('Nodes visited: 3\n--- END_OF_')
        self.proc.write('INSTANCE ---\n')
        lines, status = read_instance(self.proc, 1.0)
        self.assertEqual((lines, status), (['Nodes visited: 3\n', END], 'ok'))

    def test_marker_text_inside_a_longer_line_does_not_end_the_instance(self):
        self.proc.write('note --- END_OF_INSTANCE --- later\n')
        lines, status = read_instance(self.proc, 0.05)
        self.assertEqual(status, 'timeout')
        self.assertEqual(lines, ['note --- END_OF_INSTANCE --- later\n'])

    def test_timeout_returns_partial_output(self):
        self.proc.write('Nodes visited: 4\n')
        lines, status = read_instance(self.proc, 0.05)
        self.assertEqual((lines, status), (['Nodes visited: 4\n'], 'timeout'))

    def test_eof_before_marker_is_an_error(self):
        self.proc.write('Nodes visited: 5\n')
        self.proc.close_writer()
        lines, status = read_instance(self.proc, 1.0)
        self.assertEqual((lines, status), (['Nodes visited: 5\n'], 'error'))

    def test_spsa_reader_maps_failures_to_none(self):
        self.proc.write('Nodes visited: 6\n' + END)
        self.assertEqual(tuning.read_with_timeout(self.proc, 1.0),
                         ['Nodes visited: 6\n', END])
        self.assertIsNone(tuning.read_with_timeout(self.proc, 0.05))


if __name__ == '__main__':
    unittest.main()
