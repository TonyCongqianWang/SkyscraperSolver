"""Chunked stdin-mode reader: instance boundaries, leftovers, timeouts, EOF."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'python_scripts'))
import comparison_measurements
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

    def test_marker_split_across_reads_waits_for_the_full_line(self):
        # Both writes reach the pipe before the first read, so shrink the
        # chunk size to split the marker (and a 2-byte character) across reads.
        self.proc.write('Gr\u00f6\u00dfe: 3\n--- END_OF_')
        self.proc.write('INSTANCE ---\n')
        with patch.object(comparison_measurements, 'READ_CHUNK', 3), \
                patch.object(comparison_measurements.os, 'read',
                             wraps=os.read) as raw_read:
            lines, status = read_instance(self.proc, 1.0)
        self.assertEqual((lines, status), (['Gr\u00f6\u00dfe: 3\n', END], 'ok'))
        self.assertGreater(raw_read.call_count, 1)
        self.assertEqual(raw_read.call_args_list[0].args[1], 3)

    def test_scan_resumes_at_the_last_complete_line(self):
        # Many small reads: each scan starts at a line boundary past the
        # lines already checked, and the result matches a single read.
        output = ('a\nnote --- END_OF_INSTANCE --- later\n' + 'x' * 10
                  + '\nNodes visited: 7\n' + END + 'next')
        self.proc.write(output)
        starts = []
        real_end = comparison_measurements._instance_end

        def spy(data, start=0):
            starts.append(start)
            self.assertTrue(start == 0 or data[start - 1:start] == b'\n')
            return real_end(data, start)

        with patch.object(comparison_measurements, 'READ_CHUNK', 4), \
                patch.object(comparison_measurements, '_instance_end', spy):
            lines, status = read_instance(self.proc, 1.0)
        self.assertEqual(status, 'ok')
        self.assertEqual(lines, ['a\n', 'note --- END_OF_INSTANCE --- later\n',
                                 'x' * 10 + '\n', 'Nodes visited: 7\n', END])
        self.assertTrue(b'next'.startswith(self.proc.pending_output))
        self.assertEqual(starts, sorted(starts))
        self.assertEqual(starts[-1], len('a\nnote --- END_OF_INSTANCE --- later\n'
                                         + 'x' * 10 + '\nNodes visited: 7\n'))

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


def test_lines_split_on_newline_only():
    data = b'Nodes visited: 3\rjunk\x0cX\n\xe2\x80\xa8tail'
    assert comparison_measurements._decode_lines(data) == [
        'Nodes visited: 3\rjunk\x0cX\n', '\u2028tail']
