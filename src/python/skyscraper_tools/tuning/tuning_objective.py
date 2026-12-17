"""Single source of truth for the SPSA and sweep training objective.

The primary objective solves every puzzle with max_solutions=2: find a
solution and prove that it is unique (the CLI's -s 2). max_solutions=0 (full
enumeration) and 1 (first solution) stay selectable with --max-solutions; the
CLI-era mixing of -s 1 and -s 0 panels is gone.

For each puzzle size the loss is the mean of log((x + shift) / (reference +
shift)) over the panel, for the time measure x (predicted work seconds or
elapsed native seconds) and for search nodes. Shifts come from spsa_metrics,
multiplied by the run's shift scale; references centre the loss at the
defaults and do not change its gradient. A size group's loss is the
SIZE_WEIGHTS-weighted sum of its sizes' losses.

The shift scale moves the loss from a geometric towards an arithmetic mean:
once the shift is well above typical values, log(x + shift) is about
log(shift) + x / shift. At the p75 shifts (scale 1) one size 9 puzzle blown
up to 1.5 s among 15,000 weighs less than a 0.05 % gain on all of them, so a
tuner trades rare blowups for small typical gains; at scale 30 it does not
(docs/spsa-workflow.md, "Shift scale"). The reported SGMs keep the p75 shift.
"""
import math

from skyscraper_tools.tuning.spsa_metrics import (get_sgm_shifts, mean_log_shifted, shifted_geo_mean, size_group,
                          time_measure)

WORK = "work"
TIME_NODES = "nodes-time"  # elapsed native time + search nodes
DEFAULT_OBJECTIVE = WORK
OBJECTIVE_TIME_MEASURE = {WORK: "work", TIME_NODES: "elapsed"}

DEFAULT_MAX_SOLUTIONS = 2
MAX_SOLUTIONS_CHOICES = (0, 1, 2)

# SPSA puzzles per iteration. max_solutions=2 solves take a median of about
# 0.26 ms (size 7), 0.75 ms (size 8) and 1.6 ms (size 9) elapsed with the
# defaults; the masked tuning databases are large enough that larger batches
# cut gradient noise and cover more of the train split.
DEFAULT_BATCH_SIZES = {7: 1024, 8: 512, 9: 256}
# SPSA perturbation pairs per iteration.
DEFAULT_DIRECTIONS = 8

# Default comparisons run on a fixed val subset: DEFAULT_VALIDATION_COUNT
# puzzles per size group, drawn with VALIDATION_SUBSET_SEED, so every run
# compares on the same puzzles. Training seeds must differ from it.
DEFAULT_VALIDATION_COUNT = 10000
VALIDATION_SUBSET_SEED = 271828

# Tuning size argument -> puzzle database group and its puzzle sizes.
GROUPS = {7: "le7", 8: "s8", 9: "s9"}
GROUP_SIZES = {7: (5, 6, 7), 8: (8,), 9: (9,)}

# Loss weight of each puzzle size within its group. le7 weighs sizes 5, 6
# and 7 1:2:4 (its database holds them 1:5:20), and panels are drawn in the
# same ratio (tuning_work_runtime.size_shares), so the group loss is the mean
# per-puzzle loss of the panel and size 7 no longer drowns out sizes 5 and 6.
SIZE_WEIGHTS = {7: {5: 1 / 7, 6: 2 / 7, 7: 4 / 7}, 8: {8: 1.0}, 9: {9: 1.0}}

# (size, max_solutions): {"work": s, "elapsed": s, "nodes": n}. For -s 2 these are
# the shifted geometric means of the defaults on the measured format 3 train sample
# (with the spsa_metrics shifts), so the loss of the defaults is about zero.
REFERENCES = {
    (5, 2): {"work": 3.6e-05, "elapsed": 2.4e-05, "nodes": 4.5},
    (6, 2): {"work": 0.00011, "elapsed": 8.3e-05, "nodes": 32.0},
    (7, 2): {"work": 0.00037, "elapsed": 0.00023, "nodes": 150.0},
    (8, 2): {"work": 0.00076, "elapsed": 0.00057, "nodes": 220.0},
    (9, 2): {"work": 0.0024, "elapsed": 0.0017, "nodes": 800.0},
}
_LEGACY_REFERENCES = {  # group: (single -s 1, enumeration -s 0) as (seconds, nodes)
    7: ((0.005, 350.0), (0.01, 2000.0)),
    8: ((0.1, 5000.0), (1.0, 50000.0)),
    9: ((0.1, 20000.0), (0.1, 20000.0)),
}
for _size in (5, 6, 7, 8, 9):
    for _max_solutions, (_seconds, _nodes) in (
            (1, _LEGACY_REFERENCES[size_group(_size)][0]),
            (0, _LEGACY_REFERENCES[size_group(_size)][1])):
        REFERENCES[(_size, _max_solutions)] = {
            "work": _seconds, "elapsed": _seconds, "nodes": _nodes}

# Multiplier of the spsa_metrics shifts in the training loss. The sweep
# defaults to SWEEP_SHIFT_SCALE; SPSA keeps 1 by default, because its batch
# is split over the perturbation directions (32 size 9 puzzles each by
# default), too few for a mean-like loss.
SWEEP_SHIFT_SCALE = 30.0
SPSA_SHIFT_SCALE = 1.0

# nodes-time sweeps score fraction * time + (1 - fraction) * nodes.
SWEEP_TIME_WEIGHTS = {7: 0.7, 8: 0.64, 9: 0.66}


def get_references(size, max_solutions=DEFAULT_MAX_SOLUTIONS, measure="elapsed"):
    entry = REFERENCES[(int(size), int(max_solutions))]
    return entry[time_measure(measure)], entry["nodes"]


def size_losses(size, max_solutions, seconds, nodes, measure="elapsed",
                shift_scale=1.0):
    """Centred mean-log losses (time, nodes) of one size, with the shifts
    multiplied by shift_scale, and their SGMs at the unscaled shifts."""
    if not shift_scale > 0:
        raise ValueError("shift_scale must be positive")
    time_shift, node_shift = get_sgm_shifts(size, max_solutions, measure)
    time_ref, node_ref = get_references(size, max_solutions, measure)
    return (
        mean_log_shifted(seconds, time_shift * shift_scale, time_ref),
        mean_log_shifted(nodes, node_shift * shift_scale, node_ref),
        shifted_geo_mean(seconds, time_shift),
        shifted_geo_mean(nodes, node_shift),
    )


def group_weights(group, sizes):
    """SIZE_WEIGHTS of the sizes present, normalised to sum to one."""
    weights = {size: SIZE_WEIGHTS[group][size] for size in sizes}
    total = sum(weights.values())
    if not weights or total <= 0:
        raise ValueError(f"no weighted sizes for group {group}: {sorted(sizes)}")
    return {size: weight / total for size, weight in weights.items()}


def group_losses(group, max_solutions, by_size, measure="elapsed", shift_scale=1.0):
    """Aggregate {size: (seconds, nodes)} into weighted (time, nodes) losses.

    Returns (time_loss, nodes_loss, per_size) where per_size maps each size to
    its weight, losses and SGMs.
    """
    weights = group_weights(group, by_size)
    time_loss = nodes_loss = 0.0
    per_size = {}
    for size, (seconds, nodes) in sorted(by_size.items()):
        t, n, sgm_t, sgm_n = size_losses(size, max_solutions, seconds, nodes, measure,
                                         shift_scale)
        time_loss += weights[size] * t
        nodes_loss += weights[size] * n
        per_size[size] = dict(weight=weights[size], time_loss=t, nodes_loss=n,
                              sgm_time=sgm_t, sgm_nodes=sgm_n)
    return time_loss, nodes_loss, per_size


def sweep_score(size, time_loss, nodes_loss, objective=DEFAULT_OBJECTIVE):
    if objective == WORK:
        result = time_loss
    elif objective == TIME_NODES:
        fraction = SWEEP_TIME_WEIGHTS[size]
        result = fraction * time_loss + (1.0 - fraction) * nodes_loss
    else:
        raise ValueError(f"Unknown objective: {objective}")
    if not math.isfinite(result):
        raise ValueError("Nonfinite tuning objective")
    return result


def spsa_components(time_loss, nodes_loss, objective=DEFAULT_OBJECTIVE):
    """SPSA expects two gradients; work uses one identical scalar twice.

    Keeping equal streams preserves the existing SPSA step and momentum
    clipping exactly while optimizing a single work objective.
    """
    if objective == WORK:
        return time_loss, time_loss
    if objective == TIME_NODES:
        return time_loss, nodes_loss
    raise ValueError(f"Unknown objective: {objective}")
