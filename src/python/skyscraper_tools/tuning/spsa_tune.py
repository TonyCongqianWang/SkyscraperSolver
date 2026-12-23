#!/usr/bin/env python3
"""SPSA tuning of the solver parameters on the Python interface.

Every iteration draws fresh training batches from the puzzle database of the
size group (``<data-dir>/<le7|s8|s9>.sqlite``, train split) and scores each
perturbed parameter set with one persistent InterfaceRunner. The default
objective is predicted work under max_solutions=2; see docs/spsa-workflow.md.

    python -m skyscraper_native.build
    python -m skyscraper_tools.tuning.spsa_tune --size 9 --iterations 200 --log scratch/s9.log
"""
import argparse
from collections import deque
from dataclasses import dataclass
import math
import os
from pathlib import Path
import random
import sys

import numpy as np

from skyscraper_tools.repository import ROOT

ROOT_DIR = str(ROOT)

from skyscraper_native.param_metadata import (PARAM_METADATA, get_active_param_names, project_theta,  # noqa: E402
                            to_unit, from_unit, require_feasible, require_tunable)
from skyscraper_tools.tuning.spsa_metrics import get_sgm_shifts  # noqa: E402
from skyscraper_tools.tuning.tuning_objective import (WORK, TIME_NODES, DEFAULT_OBJECTIVE, DEFAULT_MAX_SOLUTIONS,  # noqa: E402
                              DEFAULT_BATCH_SIZES, DEFAULT_DIRECTIONS, DEFAULT_VALIDATION_COUNT,
                              GROUPS, GROUP_SIZES, MAX_SOLUTIONS_CHOICES,
                              OBJECTIVE_TIME_MEASURE, SIZE_WEIGHTS, VALIDATION_SUBSET_SEED,
                              get_references,
                              group_losses, spsa_components, SPSA_SHIFT_SCALE)
from skyscraper_tools.tuning.tuning_work_runtime import (DEFAULT_DATA_DIR, DEFAULT_MODEL, DEFAULT_TIMEOUT_PENALTY,  # noqa: E402
                                 DEFAULT_WORK_WATCHDOG, TuningEvaluator, _available_cpus,
                                 database_identity, database_path, effective_work_budget,
                                 generator, open_database, refs_identity, sample_panel)
from skyscraper_tools.tuning.spsa_run_metadata import build_run_metadata, save_run_metadata  # noqa: E402

COMPARISON_TRAIN_FRACTION = 0.10
DEFAULT_COMPARISON_COUNT = DEFAULT_VALIDATION_COUNT
DEFAULT_COMPARISON_SEED = VALIDATION_SUBSET_SEED

# Globals
LOG_FILE_HANDLE = None
# Largest step per iteration, in perturbation widths of the parameter.
DEFAULT_STEP_CAP = 0.25
# a, in perturbation widths: steps are taken in width coordinates (see the step).
# Wave 11 (s9 strategy, 5x600 iterations from 7906): lr 2 moved runs ~3 widths
# and was never worse than the start; lr 6 and 8 cost lvl3 about 1.3% SGM.
DEFAULT_LR = 2.0
# Largest distance of a parameter from the run's start, in its perturbation
# widths: one run (and so one aggregated round) moves a parameter at most this
# far before the next round re-measures from there. Without it, round 12
# (December 2026) moved CP_PERIOD_COEF_SCALE_P1_64 15.5 widths (52x) and cost
# lvl3 2.7%.
DEFAULT_TRUST_RADIUS = 4.0
# The running gradient scale takes each iteration's norm at most this many
# times the current scale. Only the scale update is clipped, never the
# gradient: a rare blowup is the loss's real signal (see the step).
DEFAULT_SCALE_CLIP = 2.5
# A probe pair whose loss difference exceeds SPIKE_RATIO times the running
# median of |difference| (over the last SPIKE_WINDOW pairs, once there are
# SPIKE_MIN_HISTORY) is a blowup spike, attributed to the parameters by the
# side they were probed on (blowup_damping).
DEFAULT_SPIKE_RATIO = 8.0
SPIKE_WINDOW = 256
SPIKE_MIN_HISTORY = 32
# Sidecar 'optimizer' of SPSA runs that step in perturbation widths; runs
# without the key stepped in range units (aggregate_runs.py).
SPSA_OPTIMIZER = 'spsa_widths'
# Decay of the running gradient-norm scale that normalizes the gradients.
EMA_BETA = 0.90
RUN_METADATA = None


def project_constraints(theta, movable=None):
    """Enforce the bounds and PARAM_CONSTRAINTS on theta (tuning coordinates).

    The constrained parameters are projected in physical values by
    param_metadata.project_onto_constraints: the result satisfies every
    constraint and bound. movable (a set of indices), if given, restricts
    the projection to those coordinates: with one side movable that side
    takes the whole correction, with neither the pair is left alone, so
    inactive and frozen coordinates never move.
    """
    return project_theta(theta, movable)


def tuned_indices(tune_mode, size):
    """Indices of the coordinates SPSA moves: the requested parameters with a
    nonempty range. Raises ValueError for a frozen or unknown request."""
    requested_names = get_active_param_names(tune_mode, size)
    require_tunable(requested_names)
    return [i for i, (name, pmin, pmax, *_) in enumerate(PARAM_METADATA)
            if pmax > pmin and name in requested_names]


def require_feasible_start(tune_mode, size):
    """Fail before any work if the tuned coordinates cannot satisfy the bounds
    and constraints with the others fixed at their starting values: every
    projection of the run would raise."""
    require_feasible(get_default_theta(), set(tuned_indices(tune_mode, size)),
                     f'SPSA, size {size}, tune mode {tune_mode}')


def log_print(*args, **kwargs):
    print(*args, **kwargs)
    if LOG_FILE_HANDLE:
        print(*args, **kwargs, file=LOG_FILE_HANDLE)
        LOG_FILE_HANDLE.flush()


# theta holds tuning coordinates in [0, 1] (param_metadata.to_unit): SPSA
# steps, perturbations and clipping act on them, so log-scaled parameters
# move multiplicatively. Physical values always come from from_unit.
def get_physical_params(theta):
    phys = {}
    for val, row in zip(theta, PARAM_METADATA):
        phys[row[0]] = from_unit(row, val)
    return phys


def get_default_theta():
    return [to_unit(row, row[3]) for row in PARAM_METADATA]


def candidate_parameters(theta, active_names):
    """Physical values of the active parameters of theta. Inactive and frozen
    parameters are never sent, so they keep the library's compiled defaults
    (run_spsa keeps their coordinates at the start)."""
    return {row[0]: from_unit(row, value)
            for row, value in zip(PARAM_METADATA, theta) if row[0] in active_names}


def swa_average(swa_sum, count, start, active_indices):
    """Tail average of the active coordinates; the others stay bit-identical
    to start (averaging copies of a constant can drift by a few ulps)."""
    average = list(start)
    for i in active_indices:
        average[i] = swa_sum[i] / count
    return average


# --- Training data ---

def sample_training_panel(database, count, rng):
    """{size: PuzzleBatch} of count train puzzles, sizes in loss-weight ratio."""
    return sample_panel(database, "train", count, generator(rng))


class PanelHead:
    """The first `limit` puzzles drawn for training, per size, without repeats."""

    def __init__(self, limit):
        self.limit = max(0, int(limit))
        self.refs = {}
        self.count = 0

    def add(self, panel):
        for size, batch in sorted(panel.items()):
            if self.count >= self.limit:
                return
            take = batch.refs[:self.limit - self.count]
            merged = np.concatenate([self.refs.get(size, np.empty((0, 2), np.int64)), take])
            _, first = np.unique(merged, axis=0, return_index=True)
            self.refs[size] = merged[np.sort(first)]
            self.count = sum(len(refs) for refs in self.refs.values())


# --- Loss evaluation (shared numerical policy in tuning_objective.py) ---

def build_loss_evaluator(evaluator, panel, group, objective=DEFAULT_OBJECTIVE,
                         max_solutions=DEFAULT_MAX_SOLUTIONS, active_names=None,
                         shift_scale=SPSA_SHIFT_SCALE):
    """theta -> (time loss, nodes loss, info) on one fixed panel.

    Each size of the panel runs in its own runner call; the group loss weighs
    the sizes by tuning_objective.SIZE_WEIGHTS. info holds the row, timeout
    and LIMIT counts and the per-size losses.
    """
    measure = OBJECTIVE_TIME_MEASURE[objective]

    def get_loss(config_theta):
        parameters = candidate_parameters(config_theta, active_names or set())
        results = {size: evaluator.evaluate(batch, parameters)
                   for size, batch in sorted(panel.items())}
        time_loss, nodes_loss, per_size = group_losses(
            group, max_solutions, {size: (r.seconds, r.nodes) for size, r in results.items()},
            measure, shift_scale)
        for size, result in results.items():
            per_size[size].update(result.counts())
        info = {key: sum(r.counts()[key] for r in results.values())
                for key in ('rows', 'timeouts', 'limits')}
        info['per_size'] = per_size
        return (*spsa_components(time_loss, nodes_loss, objective), info)

    return get_loss


# --- Output Helpers ---

def resolve_winners_filename(size):
    os.makedirs(os.path.join(ROOT_DIR, "scratch"), exist_ok=True)
    base_path = f"scratch/spsa_winners_s{size}"
    ext = ".txt"
    idx = 0
    while os.path.exists(os.path.join(ROOT_DIR, f"{base_path}_{idx}{ext}")):
        idx += 1
    return os.path.join(ROOT_DIR, f"{base_path}_{idx}{ext}")


def save_winners(filename, theta_vals, label, size, active_names):
    phys = get_physical_params(theta_vals)
    with open(filename, "w") as f:
        mode = RUN_METADATA['tune_mode'] if RUN_METADATA else 'unknown'
        f.write(f"SPSA WINNING PARAMETERS FOR SIZE {size} ({label}; mode={mode})\n")
        f.write("==============================================\n")
        for name, val in phys.items():
            if name not in active_names:
                continue
            f.write(f"#define {name} {val}\n")
    if RUN_METADATA:
        save_run_metadata(filename, RUN_METADATA, label)


def report_parameter_values(initial_values, final_values, active_names):
    names = [name for name in initial_values if name in active_names]
    width = max([len('Parameter')] + [len(name) for name in names])
    log_print("\nTuned Parameter Values (physical units):")
    log_print(f"{'Parameter':<{width}} | {'Start':>14} | {'End':>14} | {'Abs. Change':>14}")
    log_print('-' * (width + 51))
    for name in names:
        start, end = initial_values[name], final_values[name]
        log_print(f"{name:<{width}} | {start:>14.10g} | {end:>14.10g} | {abs(end - start):>14.10g}")


def blowup_damping(step, side, spikes):
    """Factor for a step of a parameter whose probes saw blowups.

    side is the parameter's signed blowup count: +1 for every spike whose
    blown-up probe had the parameter on its high side, -1 on its low side;
    spikes is the number of spikes. A parameter unrelated to the blowups
    sits at side**2 / spikes ~ 1 (a random walk); one that sits on the
    blowup side every time reaches side**2 / spikes = spikes. A step that
    moves the parameter towards its blowup side (theta -= step, so the move
    is -step) is divided by that z**2 when it exceeds 1; steps away from it,
    and steps of unrelated parameters, keep their size.
    """
    if spikes <= 0 or side == 0 or -step * side <= 0:
        return 1.0
    return 1.0 / max(1.0, side * side / spikes)


def report_blowups(blowup_side, spikes, active_indices):
    """Log and return the parameters whose blowups sat on one side (z >= 2)."""
    log_print(f"Blowup spikes: {spikes}")
    flagged = {}
    for i in active_indices:
        if spikes and blowup_side[i] ** 2 / spikes >= 4.0:
            name = PARAM_METADATA[i][0]
            flagged[name] = 'high' if blowup_side[i] > 0 else 'low'
            log_print(f"  {name}: blowups on its {flagged[name]} side "
                      f"({blowup_side[i]:+d} of {spikes}, z={blowup_side[i] / math.sqrt(spikes):+.1f})")
    return flagged


def bias_corrected(ema_sum, beta, k):
    """The mean of an exponential average started at zero, after k updates."""
    return ema_sum / (1.0 - beta ** k)


def log_iteration_status(k, grad_time_norm, grad_nodes_norm, ema_time_norm, ema_nodes_norm,
                         counts=None, spikes=None):
    normalized_time = grad_time_norm / max(1e-5, ema_time_norm)
    normalized_nodes = grad_nodes_norm / max(1e-5, ema_nodes_norm)
    suffix = ""
    if counts is not None:
        suffix = f" | Timeouts: {counts['timeouts']}/{counts['rows']}"
    if spikes is not None:
        suffix += f" | Spikes: {spikes}"
    log_print(f"Iter {k:3d} | "
              f"GradNormClipped(T/N): {grad_time_norm:.4f}/{grad_nodes_norm:.4f} | "
              f"GradEMA(T/N): {ema_time_norm:.4f}/{ema_nodes_norm:.4f} | "
              f"GradNormalized(T/N): {normalized_time:.4f}/{normalized_nodes:.4f}{suffix}")


def make_perturbation_directions(active_indices, dimensions, count):
    """Randomized orthogonal Hadamard rows, or independent Rademacher fallback."""
    n = len(active_indices)
    if count == 1:
        # Preserve the original RNG draws, including draws for inactive parameters.
        return [[random.choice([-1.0, 1.0]) for _ in range(dimensions)]]
    if n and n & (n - 1) == 0 and count <= n:
        # Sylvester Hadamard matrix: row/column permutations and sign flips
        # preserve exact orthogonality on the active coordinates.
        rows = random.sample(range(n), count)
        columns = random.sample(range(n), n)
        signs = [random.choice([-1.0, 1.0]) for _ in range(n)]
        directions = []
        for row in rows:
            delta = [0.0] * dimensions
            for col, index in enumerate(active_indices):
                parity = (row & columns[col]).bit_count() % 2
                delta[index] = signs[col] * (-1.0 if parity else 1.0)
            directions.append(delta)
        return directions
    active_set = set(active_indices)
    return [[random.choice([-1.0, 1.0]) if i in active_set else 0.0
             for i in range(dimensions)] for _ in range(count)]


def report_sensitivity_analysis(grad_time_sum, grad_nodes_sum, iterations, directions=1,
                                active_names=None, initial_values=None, final_values=None):
    log_print("\nParameter Sensitivity Analysis (Average Absolute Gradient):")
    names = [name for name, *_ in PARAM_METADATA if active_names is None or name in active_names]
    width = max([len('Parameter')] + [len(name) for name in names])
    log_print(f"{'Parameter':<{width}} | {'Time Loss Sens.':>16} | {'Node Loss Sens.':>16} | {'Total Sens.':>12} | {'Abs. Change':>14}")
    log_print('-' * (width + 70))
    sens_data = []
    for i, (name, *_) in enumerate(PARAM_METADATA):
        if active_names is not None and name not in active_names:
            continue
        if directions == 1:
            avg_gt = avg_gn = total_sens = None
        else:
            avg_gt = grad_time_sum[i] / iterations
            avg_gn = grad_nodes_sum[i] / iterations
            total_sens = avg_gt + avg_gn
        change = (abs(final_values[name] - initial_values[name])
                  if initial_values is not None and final_values is not None else None)
        sens_data.append((name, avg_gt, avg_gn, total_sens, change))
    sens_data.sort(key=lambda row: row[3] if row[3] is not None else -1, reverse=True)
    for name, avg_gt, avg_gn, total_sens, change in sens_data:
        sensitivities = ['N/A' if value is None else f'{value:.6f}'
                         for value in (avg_gt, avg_gn, total_sens)]
        change_text = 'N/A' if change is None else f'{change:.10g}'
        log_print(f"{name:<{width}} | {sensitivities[0]:>16} | {sensitivities[1]:>16} | "
                  f"{sensitivities[2]:>12} | {change_text:>14}")


def objective_metadata(group, objective, max_solutions, shift_scale=SPSA_SHIFT_SCALE):
    """Shifts, references and size weights of the training loss.

    sgm_shifts are the unscaled table values; the loss uses them times
    shift_scale.
    """
    measure = OBJECTIVE_TIME_MEASURE[objective]
    sizes = GROUP_SIZES[group]
    return {
        'shift_scale': shift_scale,
        'sgm_shifts': {size: dict(zip(('time', 'nodes'),
                                      get_sgm_shifts(size, max_solutions, measure)))
                       for size in sizes},
        'references': {size: dict(zip(('time', 'nodes'),
                                      get_references(size, max_solutions, measure)))
                       for size in sizes},
        'size_weights': {size: SIZE_WEIGHTS[group][size] for size in sizes},
        'time_measure': measure,
    }


# --- Comparison Runner ---

def comparison_paths(args, suffix):
    base = os.path.splitext(args.log or os.path.join(
        ROOT_DIR, 'scratch', f'spsa_s{args.size}_{args.seed}.log'))[0]
    return (f"{base}_{suffix}{os.path.splitext(args.log)[1]}" if args.log else None,
            f"{base}_{suffix}_instances.jsonl")


def run_post_tuning_comparison(args, database, identity, train_refs, parameters):
    """Tuned vs default parameters on one native_tunable library.

    Compares a val subset of args.comparison_count puzzles drawn with
    args.comparison_seed and, if train_refs ({size: refs}, the first 10% of
    the training panel; --compare-train) holds any, those too. Returns the
    summary paths; raises if a comparison is invalid.
    """
    from contextlib import ExitStack
    from skyscraper_native.runner import InterfaceRunner
    from skyscraper_tools.benchmarking import compare_performance

    group = database.group
    train_tasks = [
        (f'{group} training panel, first 10%, size {size}',
         database.materialize(refs),
         dict(database=identity, split='train', selection='first 10% of the training panel',
              refs=refs_identity({size: refs})))
        for size, refs in sorted(train_refs.items()) if len(refs)]
    val_tasks = compare_performance.database_tasks(
        database, 'val', args.comparison_count, args.comparison_seed,
        label=f'{group} val', identity=identity)
    workers = min(_available_cpus(), args.max_workers)
    options = dict(repeats=args.comparison_repeats, warmup=args.comparison_warmup,
                   timeout=args.comparison_timeout, max_solutions=args.max_solutions,
                   timeout_penalty=args.comparison_timeout_penalty,
                   win_tolerance=args.comparison_win_tolerance)
    paths = {}
    reports = []
    with ExitStack() as stack:
        runner = stack.enter_context(InterfaceRunner('native_tunable', workers=workers,
                                                     pin_cpus=True))
        work = (compare_performance.open_work_prediction(stack, workers, args.work_model)
                if getattr(args, 'report_work_prediction', False) else None)
        for name, title, tasks in (
                ('train', 'TRAINING PANEL PERFORMANCE COMPARISON (first 10%)', train_tasks),
                ('val', 'VALIDATION SET PERFORMANCE COMPARISON', val_tasks)):
            if not tasks:
                continue
            log_path, records_path = comparison_paths(args, name)
            reports += compare_performance.run_comparison(
                runner, tasks, parameters, title=title, log_path=log_path,
                records_path=records_path, work=work, **options)
            paths[name] = os.path.splitext(records_path)[0] + '_summary.json'
    if any(not report['valid'] for report in reports):
        raise RuntimeError('Post-tuning comparison invalid; inspect per-instance records')
    return paths


# --- Core SPSA Loop ---

@dataclass
class SpsaResult:
    theta: list            # final (SWA) tuning coordinates
    train_refs: dict       # {size: refs}: first 10% of the training panel (--compare-train)
    winners: str           # winners file path
    active_names: set


def run_spsa(args, evaluator, database, max_workers=1, data_identity=None):
    """Optimise theta with SPSA; returns an SpsaResult."""
    alpha = args.alpha
    gamma = args.gamma
    c = args.perturb
    a = args.lr
    A = 40
    iterations = args.iterations
    objective = getattr(args, 'objective', DEFAULT_OBJECTIVE)
    max_solutions = getattr(args, 'max_solutions', DEFAULT_MAX_SOLUTIONS)

    batch_size = args.batch_size if args.batch_size is not None else DEFAULT_BATCH_SIZES[args.size]

    directions = getattr(args, 'directions', 1)
    if directions < 1 or directions > batch_size:
        raise ValueError("directions must be between 1 and the batch size")
    log_print(f"SPSA Batch Size configured: {batch_size}; directions: {directions}")

    active_indices = tuned_indices(args.tune_mode, args.size)
    active_names = {PARAM_METADATA[i][0] for i in active_indices}
    active_index_set = set(active_indices)
    # Only active coordinates move, also in the constraint projections.
    theta = project_constraints(get_default_theta(), active_index_set)
    theta_start = list(theta)
    initial_values = get_physical_params(theta)
    swa_theta = [0.0] * len(theta)
    swa_count = 0

    grad_time_sum = [0.0] * len(theta)
    grad_nodes_sum = [0.0] * len(theta)

    swa_start = max(1, iterations - 9)
    head = PanelHead(min(math.ceil(COMPARISON_TRAIN_FRACTION * iterations * batch_size),
                         getattr(args, 'comparison_count', DEFAULT_COMPARISON_COUNT))
                     if getattr(args, 'compare_train', False) else 0)

    winners_filename = resolve_winners_filename(args.size)
    log_print(f"SPSA winners file resolved to: {winners_filename}")
    global RUN_METADATA
    datasets = {'train': dict(data_identity or {}, split='train',
                              sampling='fresh uniform batch per direction and iteration')}
    RUN_METADATA = build_run_metadata(
        args, datasets, PARAM_METADATA, active_names,
        max_workers, initial_values)
    RUN_METADATA['optimizer'] = SPSA_OPTIMIZER
    RUN_METADATA['objective_mode'] = objective
    RUN_METADATA['max_solutions'] = max_solutions
    RUN_METADATA['batch_size'] = batch_size
    if evaluator is not None and hasattr(evaluator, 'describe'):
        description = evaluator.describe()
        RUN_METADATA['evaluation'] = description
        RUN_METADATA['work_model_sha256'] = description['work_model_sha256']
        RUN_METADATA['work_model_source'] = description['work_model_source']
        RUN_METADATA['build_info'] = description['build_info']
    if args.size in GROUPS:
        RUN_METADATA.update(objective_metadata(args.size, objective, max_solutions,
                                               getattr(args, 'shift_scale', SPSA_SHIFT_SCALE)))
    RUN_METADATA['evaluations'] = evaluations = []
    RUN_METADATA['timeouts_total'] = 0
    save_run_metadata(winners_filename, RUN_METADATA, 'Started')

    # Optimizer state: plain SGD on the normalized gradient, without momentum
    # (docs/spsa-workflow.md, "SPSA update").
    step_cap = getattr(args, 'step_cap', DEFAULT_STEP_CAP)
    trust_radius = getattr(args, 'trust_radius', DEFAULT_TRUST_RADIUS)
    scale_clip = getattr(args, 'scale_clip', DEFAULT_SCALE_CLIP)
    spike_ratio = getattr(args, 'spike_ratio', DEFAULT_SPIKE_RATIO)
    recent_diffs = deque(maxlen=SPIKE_WINDOW)
    blowup_side = [0] * len(theta)
    spikes = 0

    # Running gradient-norm scale, bias-corrected like Adam: the sums start at
    # zero and are divided by 1 - beta^k, so the first iteration already uses
    # its own norm. Starting the average at 1.0 instead (before December 2026)
    # left it far above the real norms (~1e-3), so the normalized steps were
    # tiny for the first ~60 iterations, until the start value decayed.
    ema_time_sum = 0.0
    ema_nodes_sum = 0.0
    ema_beta = EMA_BETA

    for k in range(1, iterations + 1):
        ak = a / ((k + A) ** alpha)
        ck = c / (k ** gamma)

        # Partition the existing batch budget across paired perturbation evaluations.
        sizes = [batch_size // directions + (j < batch_size % directions)
                 for j in range(directions)]
        loss_functions = []
        for part in sizes:
            panel = sample_training_panel(database, part, random)
            head.add(panel)
            loss_functions.append(build_loss_evaluator(
                evaluator, panel, args.size, objective, max_solutions, active_names,
                getattr(args, 'shift_scale', SPSA_SHIFT_SCALE)))
        perturbations = make_perturbation_directions(active_indices, len(theta), directions)

        grad_time = [0.0] * len(theta)
        grad_nodes = [0.0] * len(theta)
        pair_diffs = []
        counts = {'rows': 0, 'timeouts': 0, 'limits': 0}
        for delta, evaluator_fn, part in zip(perturbations, loss_functions, sizes):
            losses = []
            for sign in (1.0, -1.0):
                perturbed = []
                for i, value in enumerate(theta):
                    if i in active_index_set:
                        scale = PARAM_METADATA[i][5]
                        value = max(0.0, min(1.0, value + sign * ck * scale * delta[i]))
                    perturbed.append(value)
                losses.append(evaluator_fn(project_constraints(perturbed, active_index_set)))
            loss_time_plus, loss_nodes_plus, info_plus = losses[0]
            loss_time_minus, loss_nodes_minus, info_minus = losses[1]
            for info in (info_plus, info_minus):
                if isinstance(info, dict):
                    for key in counts:
                        counts[key] += int(info.get(key, 0))
            # The gradient per perturbation width: the probes sit at
            # +-ck * perturb_scale * delta, so dividing by ck * delta (not by the
            # unit displacement) gives the derivative per width, the step's unit.
            weight = part / batch_size
            pair_diffs.append((delta, 0.5 * ((loss_time_plus - loss_time_minus)
                                             + (loss_nodes_plus - loss_nodes_minus))))
            for i in active_indices:
                grad_time[i] += weight * (loss_time_plus - loss_time_minus) / (2.0 * ck * delta[i])
                grad_nodes[i] += weight * (loss_nodes_plus - loss_nodes_minus) / (2.0 * ck * delta[i])
        evaluations.append(dict(counts, iteration=k))
        RUN_METADATA['timeouts_total'] += counts['timeouts']

        if directions > 1:
            for i in active_indices:
                grad_time_sum[i] += abs(grad_time[i])
                grad_nodes_sum[i] += abs(grad_nodes[i])

        if LOG_FILE_HANDLE:
            LOG_FILE_HANDLE.write(f"Iter {k} grad_time:  {list(grad_time)}\n")
            LOG_FILE_HANDLE.write(f"Iter {k} grad_nodes: {list(grad_nodes)}\n")

        grad_time_norm = math.sqrt(sum(g**2 for g in grad_time))
        grad_nodes_norm = math.sqrt(sum(g**2 for g in grad_nodes))

        # 1. Blowup spikes: a pair whose loss difference is far above the
        # typical one blew up in one probe. Each parameter collects which side
        # of it was probed there (blowup_damping), before the pair joins the
        # running median.
        typical = sorted(recent_diffs)[len(recent_diffs) // 2] if len(recent_diffs) >= SPIKE_MIN_HISTORY else None
        for delta, diff in pair_diffs:
            if typical and abs(diff) > spike_ratio * typical:
                spikes += 1
                side = 1 if diff > 0 else -1
                for i in active_indices:
                    blowup_side[i] += side * int(delta[i])
            recent_diffs.append(abs(diff))

        # 2. Running gradient scale (bias-corrected EMA of the norm). The
        # gradient itself is never clipped; only the scale update is robust,
        # so one blowup neither vanishes from the step nor shrinks the steps of
        # the next iterations.
        if k > 1:
            time_entry = min(grad_time_norm, scale_clip * ema_time_norm)
            nodes_entry = min(grad_nodes_norm, scale_clip * ema_nodes_norm)
        else:
            time_entry, nodes_entry = grad_time_norm, grad_nodes_norm
        ema_time_sum = ema_beta * ema_time_sum + (1 - ema_beta) * max(1e-5, time_entry)
        ema_nodes_sum = ema_beta * ema_nodes_sum + (1 - ema_beta) * max(1e-5, nodes_entry)
        ema_time_norm, ema_nodes_norm = (bias_corrected(ema_time_sum, ema_beta, k),
                                         bias_corrected(ema_nodes_sum, ema_beta, k))
        grad_time_normed = [g / max(1e-5, ema_time_norm) for g in grad_time]
        grad_nodes_normed = [g / max(1e-5, ema_nodes_norm) for g in grad_nodes]

        # 3. Parameter step, in perturbation widths (ck * perturb_scale): the
        # gradient is measured per width (the probes move theta by +-width), so
        # the step is taken in the same coordinates. ak is in widths: the
        # average step is ~ ak / sqrt(D) widths and never more than step_cap,
        # so a step stays within what the probes saw. Steps towards a side
        # where blowups were seen shrink with the evidence (blowup_damping),
        # and no parameter leaves trust_radius widths around the run's start.
        theta_next = []
        for i in range(len(theta)):
            name, pmin, pmax, _, _, scale = PARAM_METADATA[i]
            is_active = (pmax > pmin) and (name in active_names)
            if is_active:
                step = ak * 0.5 * (grad_time_normed[i] + grad_nodes_normed[i])
                if step_cap > 0:
                    step = max(-step_cap, min(step_cap, step))
                step *= blowup_damping(step, blowup_side[i], spikes)
                val = theta[i] - step * ck * scale
                if trust_radius > 0:
                    radius = trust_radius * c * scale
                    val = max(theta_start[i] - radius, min(theta_start[i] + radius, val))
                val = max(0.0, min(1.0, val))
            else:
                val = theta[i]
            theta_next.append(val)
        theta = project_constraints(theta_next, active_index_set)

        if k >= swa_start:
            swa_count += 1
            for i in active_indices:
                swa_theta[i] += theta[i]

        log_iteration_status(k, grad_time_norm, grad_nodes_norm, ema_time_norm, ema_nodes_norm,
                             counts, spikes)

        if k % 100 == 0:
            if swa_count > 0:
                current_theta = swa_average(swa_theta, swa_count, theta_start, active_indices)
                label = f"SWA at Iter {k}"
            else:
                current_theta = list(theta)
                label = f"Iter {k}"
            save_winners(winners_filename, current_theta, label, args.size, active_names)
            log_print(f"Iter {k:3d} | Intermediate SPSA winners written to {winners_filename}")

    log_print("\nSPSA tuning completed!")
    flagged = report_blowups(blowup_side, spikes, active_indices)
    RUN_METADATA['blowups'] = {'spikes': spikes, 'flagged': flagged,
                               'side': {PARAM_METADATA[i][0]: blowup_side[i]
                                        for i in active_indices}}
    total_rows = sum(e['rows'] for e in evaluations)
    log_print(f"Training timeouts: {RUN_METADATA['timeouts_total']} of {total_rows} scored rows "
              f"(each charged budget x penalty)")

    if swa_count > 0:
        theta_final = swa_average(swa_theta, swa_count, theta_start, active_indices)
        log_print(f"Computed Stochastic Weight Average (SWA) over the last {swa_count} iterations.")
    else:
        theta_final = list(theta)

    final_values = get_physical_params(theta_final)
    report_parameter_values(initial_values, final_values, active_names)
    report_sensitivity_analysis(grad_time_sum, grad_nodes_sum, iterations, directions,
                                active_names, initial_values, final_values)
    RUN_METADATA['comparison_train_refs'] = refs_identity(head.refs) if head.refs else None
    save_winners(winners_filename, theta_final, "Final SWA" if swa_count > 0 else "Final",
                 args.size, active_names)
    log_print(f"\nOptimal generalizing definitions written to {winners_filename}")
    return SpsaResult(theta=theta_final, train_refs=head.refs,
                      winners=winners_filename, active_names=active_names)


# --- Main CLI Entrypoint ---

def positive_float(text):
    value = float(text)
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError('must be positive and finite')
    return value


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Run SPSA tuning for a solver size group "
                                                 "on the Python interface.")
    parser.add_argument("--size", type=int, choices=[7, 8, 9], required=True, help="Solver size group to optimize (7 uses sizes 5–7)")
    parser.add_argument("--nodes-time", action="store_const", const=TIME_NODES,
                        dest="objective", help="Tune with elapsed native time (setup + solve, pinned workers) "
                                               "+ search nodes (native_tunable) instead of predicted work")
    parser.set_defaults(objective=DEFAULT_OBJECTIVE)
    parser.add_argument("--max-solutions", type=int, choices=MAX_SOLUTIONS_CHOICES,
                        default=DEFAULT_MAX_SOLUTIONS,
                        help="Solutions to search for per puzzle: 2 finds one and proves uniqueness "
                             "(default), 1 stops at the first, 0 enumerates all")
    parser.add_argument("--shift-scale", type=float, default=SPSA_SHIFT_SCALE,
                        help="Multiplier of the SGM shifts in the training loss; larger values "
                             "weigh outliers like an arithmetic mean (default: "
                             f"{SPSA_SHIFT_SCALE:g}; see docs/spsa-workflow.md)")
    parser.add_argument("--enumeration-only", action="store_const", const=0, dest="max_solutions",
                        help="Deprecated alias of --max-solutions 0")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR,
                        help="Directory with le7/s8/s9.sqlite (default: puzzle_bank/tuning_data)")
    parser.add_argument("--database", type=Path, default=None,
                        help="Puzzle database to use instead of <data-dir>/<group>.sqlite")
    parser.add_argument("--report-work-prediction", action="store_true",
                        help="Also report predicted work in the post-tuning comparisons")
    parser.add_argument("--work-model", type=Path, default=DEFAULT_MODEL,
                        help="Compact pooled v1 work calibration file")
    parser.add_argument("--work-timeout", type=positive_float, default=None,
                        help="Predicted-work budget per puzzle in seconds; a timeout is charged "
                             "budget x --timeout-penalty (default: per size group, see SPSA_WORKFLOW.md)")
    parser.add_argument("--work-watchdog", type=positive_float, default=DEFAULT_WORK_WATCHDOG,
                        help="Thread-CPU watchdog per puzzle for the work objective; a trip "
                             f"aborts tuning without scoring (default: {DEFAULT_WORK_WATCHDOG:g}s)")
    parser.add_argument("--cpu-timeout", type=positive_float, default=None,
                        help="Thread-CPU budget per puzzle for --nodes-time; a timeout is charged "
                             "budget x --timeout-penalty (default: per size group)")
    parser.add_argument("--main-node-limit", type=int, default=None,
                        help="Optional main-node budget per puzzle; a trip is a timeout (default: off)")
    parser.add_argument("--timeout-penalty", type=float, default=DEFAULT_TIMEOUT_PENALTY,
                        help=f"Timeout charge multiplier (default: {DEFAULT_TIMEOUT_PENALTY:g}, PAR-4)")
    parser.add_argument("--iterations", type=int, default=1000, help="Number of SPSA tuning iterations")
    parser.add_argument("--log", default=None, help="Optional file path to log terminal outputs")
    parser.add_argument("--no-compare", action="store_true", help="Deactivate calling the compare solvers routine at the end of SPSA automatically")
    parser.add_argument("--lr", type=float, default=DEFAULT_LR,
                        help="SPSA initial learning rate (a), in perturbation widths "
                             f"(perturb x perturb_scale) per unit of normalized gradient (default: {DEFAULT_LR:g})")
    parser.add_argument("--alpha", type=float, default=0.0, help="SPSA learning rate decay exponent (alpha)")
    parser.add_argument("--perturb", type=float, default=0.03, help="SPSA initial perturbation step size (c)")
    parser.add_argument("--gamma", type=float, default=0.0, help="SPSA perturbation decay exponent (gamma)")
    parser.add_argument("--batch-size", type=int, default=None,
                        help="Puzzles per iteration (default: " +
                             ", ".join(f"{size}: {n}" for size, n in DEFAULT_BATCH_SIZES.items()) + ")")
    parser.add_argument("--directions", type=int, default=DEFAULT_DIRECTIONS,
                        help=f"Perturbation pairs per iteration (1 uses a single direction; default: {DEFAULT_DIRECTIONS})")
    parser.add_argument("--scale-clip", type=float, default=DEFAULT_SCALE_CLIP,
                        help="Largest gradient norm, as a multiple of the running scale, that enters the "
                             f"scale update; the gradient itself is not clipped (default: {DEFAULT_SCALE_CLIP:g})")
    parser.add_argument("--trust-radius", type=float, default=DEFAULT_TRUST_RADIUS,
                        help="Largest distance of a parameter from the run's start, in its perturbation "
                             f"widths; 0 disables it (default: {DEFAULT_TRUST_RADIUS:g})")
    parser.add_argument("--spike-ratio", type=float, default=DEFAULT_SPIKE_RATIO,
                        help="A probe pair whose loss difference exceeds this multiple of the running "
                             f"median is a blowup spike (default: {DEFAULT_SPIKE_RATIO:g})")
    parser.add_argument("--step-cap", type=float, default=DEFAULT_STEP_CAP,
                        help="Largest step of a parameter per iteration, in its own perturbation "
                             f"widths (perturb x perturb_scale); 0 disables the cap (default: {DEFAULT_STEP_CAP:g})")
    parser.add_argument("--max-workers", type=int, default=4, help="Interface runner worker processes")
    parser.add_argument("--tune-mode", choices=["all", "strategy", "math", "effective-depth"], default="all", help="Tune all parameters, shared strategy parameters (including effective depth), size-specific math constants, or only effective-depth coefficients")
    parser.add_argument('--seed', type=int, default=None, help='RNG seed; generated and recorded if omitted')
    parser.add_argument('--comparison-count', type=int, default=DEFAULT_COMPARISON_COUNT,
                        help='Val puzzles in the post-tuning comparison, and the cap on the '
                             f'first-10%% training panel (default: {DEFAULT_COMPARISON_COUNT})')
    parser.add_argument('--comparison-seed', type=int, default=DEFAULT_COMPARISON_SEED,
                        help=f'Seed of the val comparison subset (default: {DEFAULT_COMPARISON_SEED}); '
                             'must differ from --seed')
    parser.add_argument('--compare-train', action='store_true',
                        help='Also compare on the first 10%% of the training panel (default: val only)')
    parser.add_argument('--comparison-repeats', type=int, default=2, help='Even number of AB/BA comparison rounds')
    parser.add_argument('--comparison-warmup', type=int, default=1, help='Unmeasured puzzles per comparison worker')
    parser.add_argument('--comparison-timeout', type=float, default=10.0, help='Per-puzzle thread-CPU limit in the comparison (default: 10)')
    parser.add_argument('--comparison-timeout-penalty', type=float, default=4.0, help='Comparison timeout runtime multiplier (default: 4)')
    parser.add_argument('--comparison-win-tolerance', type=float, default=0.10, help='Comparison timing tie/near-best tolerance (default: 0.10)')
    args = parser.parse_args(argv)
    from skyscraper_tools.benchmarking.comparison_statistics import validate_policy
    try:
        validate_policy(args.comparison_timeout, args.comparison_timeout_penalty, args.comparison_win_tolerance)
    except ValueError as error:
        parser.error(str(error))
    if not math.isfinite(args.timeout_penalty) or args.timeout_penalty < 1:
        parser.error('timeout penalty must be finite and at least 1')
    budget = effective_work_budget(args.work_timeout, [args.size])
    if args.objective == WORK and args.work_watchdog <= budget:
        parser.error(f'--work-watchdog ({args.work_watchdog:g}s) must exceed the work budget '
                     f'({budget:g}s per puzzle)')
    if args.main_node_limit is not None and args.main_node_limit < 0:
        parser.error('main node limit must be non-negative')
    if not args.shift_scale > 0:
        parser.error('--shift-scale must be positive')
    if not args.step_cap >= 0:
        parser.error('--step-cap must be non-negative')
    if args.max_workers < 1 or args.iterations < 1 or args.directions < 1 or (args.batch_size is not None and args.batch_size < 1):
        parser.error('workers, iterations and batch size must be positive')
    batch_size = args.batch_size if args.batch_size is not None else DEFAULT_BATCH_SIZES[args.size]
    if args.directions > batch_size:
        parser.error(f'--directions ({args.directions}) must not exceed the batch size ({batch_size})')
    if args.comparison_repeats < 2 or args.comparison_repeats % 2 or args.comparison_warmup < 0 \
            or args.comparison_count < 1:
        parser.error('comparison repeats must be positive and even; warmup nonnegative; count positive')
    if args.seed is not None and args.seed == args.comparison_seed:
        parser.error(f'--seed must differ from the comparison seed ({args.comparison_seed})')
    return args


def training_seed(comparison_seed):
    """A fresh random training seed, never the comparison (validation) seed."""
    while True:
        seed = random.SystemRandom().getrandbits(64)
        if seed != comparison_seed:
            return seed


def open_evaluator(args, workers, library_dir=None, groups=None):
    return TuningEvaluator(
        args.objective, workers=workers, max_solutions=args.max_solutions,
        work_model=args.work_model, work_timeout=args.work_timeout,
        work_watchdog=args.work_watchdog, cpu_timeout=args.cpu_timeout,
        main_node_limit=args.main_node_limit, timeout_penalty=args.timeout_penalty,
        library_dir=library_dir, groups=groups or [args.size])


def _main_impl(argv=None):
    args = parse_args(argv)
    if args.seed is None:
        args.seed = training_seed(args.comparison_seed)
    random.seed(args.seed)
    max_workers = min(_available_cpus(), args.max_workers)
    require_feasible_start(args.tune_mode, args.size)

    global LOG_FILE_HANDLE
    if args.log:
        log_dir = os.path.dirname(args.log)
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)
        LOG_FILE_HANDLE = open(args.log, "w")

    database_file = args.database or database_path(args.data_dir, args.size)
    with open_database(database_file) as database:
        if database.group != GROUPS[args.size]:
            raise ValueError(f"{database_file} holds group {database.group}, not {GROUPS[args.size]}")
        identity = database_identity(database)
        log_print(f"SPSA random seed: {args.seed}")
        log_print(f"Starting SPSA optimization for size {args.size} (iterations: {args.iterations})")
        log_print(f"Training data: {identity['path']} (group {identity['group']}, "
                  f"seed {identity['seed']}, sha256 {identity['sha256'][:12]})")
        with open_evaluator(args, max_workers, groups=[args.size]) as evaluator:
            description = evaluator.describe()
            log_print(f"Training objective: {args.objective} on {description['variant']} "
                      f"(max_solutions={args.max_solutions}, budget "
                      f"{evaluator.budget(args.size):g}s per puzzle, timeouts charged "
                      f"x{args.timeout_penalty:g})")
            result = run_spsa(args, evaluator, database, max_workers, identity)

        if LOG_FILE_HANDLE:
            LOG_FILE_HANDLE.close()
            LOG_FILE_HANDLE = None

        if not args.no_compare:
            parameters = candidate_parameters(result.theta, result.active_names)
            try:
                paths = run_post_tuning_comparison(args, database, identity, result.train_refs,
                                                   parameters)
            except Exception:
                RUN_METADATA['comparison_status'] = 'failed'
                save_run_metadata(result.winners, RUN_METADATA, 'Final')
                raise
            RUN_METADATA.update(comparison_status='complete', comparison_summaries=paths)
            save_run_metadata(result.winners, RUN_METADATA, 'Final')


def main(argv=None):
    global LOG_FILE_HANDLE
    try:
        return _main_impl(argv)
    except (FileNotFoundError, ValueError) as error:
        print(f'{Path(__file__).name}: error: {error}', file=sys.stderr)
        return 2
    finally:
        if LOG_FILE_HANDLE:
            LOG_FILE_HANDLE.close()
            LOG_FILE_HANDLE = None


if __name__ == "__main__":
    sys.exit(main())
