"""Paired solver measurements with explicit failures and stable instance IDs."""
import concurrent.futures
import os
import re
import select
import subprocess
import time


def unrestricted_environment(env=None):
    """Do not let calibration-only search limits leak into full solves."""
    result = dict(os.environ if env is None else env)
    for name in ("SOLVER_CPU_TIMEOUT", "SOLVER_MAIN_NODE_LIMIT", "SOLVER_WORK_TIMEOUT"):
        result.pop(name, None)
    return result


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


def parse_output(lines, elapsed, model=None):
    text = ''.join(lines)
    status = search_status(text.splitlines())
    if status != 'ok':
        return {'seconds': elapsed, 'nodes': None, 'solutions': None,
                'status': status}
    nodes = re.search(r'^Nodes visited:\s*(\d+)', text, re.M)
    solutions = re.search(r'^(?:Unique )?Solutions found:\s*(\d+)',
                          text, re.M | re.I)
    result = {'seconds': elapsed, 'nodes': int(nodes[1]) if nodes else None,
              'solutions': int(solutions[1]) if solutions else None,
              'status': 'ok' if nodes and solutions else 'error'}
    if model is not None:
        from tuning_work_runtime import parse_record
        try:
            # Both CLI modes must emit the same labeled result fields.
            # WORK_COUNTERS is an independent, instrumented cross-check.
            if result['status'] != 'ok':
                raise ValueError(
                    "Missing Solutions found or Nodes visited in solver output; "
                    "rebuild the unified solver CLI")
            predicted, counter_nodes, counter_solutions = parse_record(
                text.splitlines(), model)
            if counter_nodes != result['nodes']:
                raise ValueError(
                    "WORK_COUNTERS nodes disagree with Nodes visited")
            if counter_solutions != result['solutions']:
                raise ValueError(
                    "WORK_COUNTERS solutions disagree with Solutions found")
            result['predicted_seconds'] = predicted
        except (ValueError, KeyError, TypeError) as exc:
            result['status'] = 'error'
            result['prediction_error'] = str(exc)
    return result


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


def measure_batch(binary, options, clues, env, workers=4, use_stdin=True,
                  warmup=1, timeout=10.0, model=None):
    """Return one record per input, including timeouts and malformed output."""
    if workers < 1 or warmup < 0 or timeout <= 0:
        raise ValueError('workers/timeout must be positive; warmup nonnegative')
    env = unrestricted_environment(env)
    indexed = list(enumerate(clues))
    groups = [indexed[i::workers] for i in range(min(workers, len(indexed)))]

    def measure_group(group):
        proc = None

        def measure(clue):
            nonlocal proc
            start = time.perf_counter()
            try:
                if use_stdin:
                    if proc is None or proc.poll() is not None:
                        stop_process(proc)
                        proc = subprocess.Popen(
                            [binary, *options.split(), '--stdin'],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, bufsize=0, env=env)
                    start = time.perf_counter()
                    proc.stdin.write(f'"{clue}"\n'.encode('utf-8'))
                    proc.stdin.flush()
                    lines, status = read_instance(proc, timeout)
                else:
                    result = subprocess.run(
                        [binary, *options.split(), clue], env=env,
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                        text=True, timeout=timeout)
                    lines = result.stdout.splitlines(keepends=True)
                    status = 'ok' if result.returncode == 0 else 'error'
                row = parse_output(lines, time.perf_counter() - start, model=model)
                if status != 'ok':
                    row['status'] = status
                if row['status'] != 'ok':
                    stop_process(proc)
                    proc = None
                return row
            except subprocess.TimeoutExpired:
                status = 'timeout'
            except (OSError, ValueError):
                status = 'error'
            stop_process(proc)
            proc = None
            return {'seconds': time.perf_counter() - start, 'nodes': None,
                    'solutions': None, 'status': status}

        try:
            for _ in range(warmup):
                measure(group[0][1])
            return [dict(measure(clue), index=index, clue=clue)
                    for index, clue in group]
        finally:
            stop_process(proc)

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        groups_results = list(pool.map(measure_group, groups))
    return sorted((row for group in groups_results for row in group),
                  key=lambda row: row['index'])
