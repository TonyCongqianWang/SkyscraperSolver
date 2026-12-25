"""Paired solver measurements with explicit failures and stable instance IDs.

Tuning comparisons measure on the Python interface (measure_batch,
predict_batch).
"""
import numpy as np

from skyscraper_tools.solver_output import result_counts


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
            **result_counts(result, index),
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
    Rows run with timing=True and the runner's row_timeout (wall
    clock); their seconds are setup_ns + solve_ns, elapsed (monotonic) native
    time. Timeouts and failures stay in the records.
    """
    if timeout <= 0 or warmup < 0:
        raise ValueError('timeout must be positive; warmup nonnegative')
    options = dict(max_solutions=max_solutions, parameters=parameters, timing=True,
                   row_timeout=timeout)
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
                        parameters=parameters, work=True, row_timeout=timeout)
    predicted = predict_rows(*model, result.work)
    rows = []
    for index in range(len(result)):
        status = row_status(int(result.status[index]))
        row = {'index': index, 'square_id': int(batch.refs[index][0]),
               'mask_index': int(batch.refs[index][1]), 'status': status,
               **result_counts(result, index),
               'solutions': int(result.solutions_found[index])}
        if status == 'ok':
            row['predicted_seconds'] = float(predicted[index])
        rows.append(row)
    return rows
