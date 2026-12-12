"""Paired solver measurements with explicit failures and stable instance IDs.

Tuning comparisons measure on the Python interface (measure_batch,
predict_batch). The CLI stream readers (search_status, parse_output,
read_instance, stop_process) remain for the legacy dataset-generation
measurements in skyscraper_tools.generation.
"""
import os
import re
import select
import time

import numpy as np


def search_status(lines, required=False):
    """Recognize optional status output; older unrestricted binaries omit it."""
    statuses = [line.strip() for line in lines
                if line.strip().split()[:1] == ["SEARCH_STATUS"]]
    if not statuses:
        return "error" if required else "ok"
    if statuses == ["SEARCH_STATUS complete"]:
        return "ok"
    if statuses == ["SEARCH_STATUS timeout"]:
        return "timeout"
    return "error"


def parse_output(lines, elapsed):
    text = ''.join(lines)
    status = search_status(text.splitlines())
    if status != 'ok':
        return {'seconds': elapsed, 'nodes': None, 'solutions': None,
                'status': status}
    nodes = re.search(r'^Nodes visited:\s*(\d+)', text, re.M)
    solutions = re.search(r'^(?:Unique )?Solutions found:\s*(\d+)',
                          text, re.M | re.I)
    return {'seconds': elapsed, 'nodes': int(nodes[1]) if nodes else None,
            'solutions': int(solutions[1]) if solutions else None,
            'status': 'ok' if nodes and solutions else 'error'}


END_OF_INSTANCE = b'--- END_OF_INSTANCE ---'
READ_CHUNK = 65536


def _instance_end(data, start=0):
    """Offset just past the end-of-instance marker line, if complete.

    start must be the beginning of a line; earlier lines are not checked.
    """
    while True:
        newline = data.find(b'\n', start)
        if newline < 0:
            return None
        if data[start:newline].strip() == END_OF_INSTANCE:
            return newline + 1
        start = newline + 1


def _decode_lines(data):
    # Split on '\n' only, as readline() did; str.splitlines() also splits on
    # '\r', '\f', '\x1c'-'\x1e', '\x85' and U+2028/U+2029.
    return re.findall(r'[^\n]*\n|[^\n]+\Z',
                      data.decode('utf-8', errors='replace'))


def read_instance(proc, timeout):
    """Read one instance's output from an unbuffered pipe in large chunks.

    readline() on an unbuffered pipe issues one read() per byte, and each
    releases the GIL. With several reader threads the resulting GIL convoy
    adds milliseconds per instance, which swamps (and can invert) the timing
    of short solves. Bytes after the marker are kept for the next call.
    """
    pending = getattr(proc, 'pending_output', b'')
    deadline = time.perf_counter() + timeout
    fd = proc.stdout.fileno()
    scanned = 0
    while True:
        end = _instance_end(pending, scanned)
        if end is not None:
            proc.pending_output = pending[end:]
            return _decode_lines(pending[:end]), 'ok'
        remaining = deadline - time.perf_counter()
        if remaining <= 0 or not select.select([fd], [], [], remaining)[0]:
            proc.pending_output = b''
            return _decode_lines(pending), 'timeout'
        chunk = os.read(fd, READ_CHUNK)
        if not chunk:
            proc.pending_output = b''
            return _decode_lines(pending), 'error'
        # Complete lines are already checked; only rescan the partial tail,
        # so the total scan cost stays linear in the output size.
        scanned = pending.rfind(b'\n') + 1
        pending += chunk


def stop_process(proc):
    if proc is None:
        return
    if proc.poll() is None:
        proc.kill()
    proc.communicate()


# -- interface measurements (tuning comparisons) ------------------------------

def row_status(status):
    """'ok' for COMPLETE/LIMIT, 'timeout' for TIMEOUT, 'error' otherwise."""
    from skyscraper_native import Status
    if status in (Status.COMPLETE, Status.LIMIT):
        return 'ok'
    return 'timeout' if status == Status.TIMEOUT else 'error'


def interface_rows(result, refs):
    """One comparison record per row of an interface RunResult with timing.

    seconds is setup_ns + solve_ns: elapsed (monotonic) native time."""
    from skyscraper_native import Status
    seconds = (result.setup_ns + result.solve_ns).astype(np.float64) / 1e9
    rows = []
    for index in range(len(result)):
        status = int(result.status[index])
        rows.append({
            'index': index,
            'square_id': int(refs[index][0]), 'mask_index': int(refs[index][1]),
            'seconds': float(seconds[index]),
            'nodes': int(result.nodes[index]),
            'main_nodes': int(result.main_nodes[index]),
            'solutions': int(result.solutions_found[index]),
            'status': row_status(status), 'raw_status': Status(status).name,
            'worker': int(result.worker[index]),
        })
    return rows


def warmup_rows(batch, warmup, workers):
    return min(len(batch), warmup * max(1, workers))


def measure_batch(runner, batch, parameters=None, *, max_solutions=2, timeout=10.0,
                  warmup=1):
    """Time a PuzzleBatch on a native_tunable runner; one record per row.

    The first warmup * workers rows run once, unmeasured, before the batch.
    Rows run with timing=True and a cpu_seconds=timeout budget (thread CPU
    time); their seconds are setup_ns + solve_ns, elapsed (monotonic) native
    time, a different clock. Timeouts and failures stay in the records.
    """
    if timeout <= 0 or warmup < 0:
        raise ValueError('timeout must be positive; warmup nonnegative')
    options = dict(max_solutions=max_solutions, parameters=parameters, timing=True,
                   cpu_seconds=timeout)
    head = warmup_rows(batch, warmup, runner.workers)
    if head:
        runner.run(batch.clues[:head], givens=batch.givens[:head], **options)
    result = runner.run(batch.clues, givens=batch.givens, **options)
    if result.cancelled:
        raise RuntimeError('Comparison run was cancelled')
    return interface_rows(result, batch.refs)


def predict_batch(runner, model, batch, parameters=None, *, max_solutions=2,
                  timeout=10.0):
    """Predicted work per row on a work runner (model already set).

    model is (intercept, coefficients in runner.work_names order). Rows that
    did not finish get no prediction.
    """
    from skyscraper_tools.tuning.tuning_work_runtime import predict_rows
    result = runner.run(batch.clues, givens=batch.givens, max_solutions=max_solutions,
                        parameters=parameters, work=True, cpu_seconds=timeout)
    predicted = predict_rows(*model, result.work)
    rows = []
    for index in range(len(result)):
        status = row_status(int(result.status[index]))
        row = {'index': index, 'square_id': int(batch.refs[index][0]),
               'mask_index': int(batch.refs[index][1]), 'status': status,
               'nodes': int(result.nodes[index]),
               'solutions': int(result.solutions_found[index])}
        if status == 'ok':
            row['predicted_seconds'] = float(predicted[index])
        rows.append(row)
    return rows
