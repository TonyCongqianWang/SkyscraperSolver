/* Probe depths per method and nesting, the two pruning schedules and their
 * dispatch: visibility propagation's per-line clocks, the lookahead's
 * per-value clocks, gates, propagation before the lookahead, one method per
 * step and branching only once neither is due; plus the local entropy gate
 * of visibility propagation on a clued line. */
#include <limits.h>
#include <assert.h>
#include <string.h>
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "pruning_configs.h"
#include "pruning_schedule.h"
#include "value_lookahead.h"
#include "prune_method_lines.h"
#include "entropy.h"
#include "prune_lookahead.h"
#include "solution_storage.h"
#include "lookahead_dive.h"
#include "prune_strat_bucket.h"
#include "params_depth_arrays.h"
#include "params_access.h"
#include "tree_search.h"
#include "solution_info.h"
#include "prune_check_constr.h"

static t_solver_state puzzle;

/* Every row and column of the 4x4 grid. */
#define ALL_LINES 0xffu

static void assert_skipped(t_lookahead_config *config)
{
    t_node_state before = *puzzle.run.cur_node;
    t_node_order cache = *puzzle.run.cur_node->order_cache;
    t_node_count visited = puzzle.run.nodes_visited;

    run_lookahead(&puzzle, config, ALL_LINES);
    assert(puzzle.run.nodes_visited == visited);
    assert(memcmp(&before, puzzle.run.cur_node, sizeof(before)) == 0);
    assert(memcmp(&cache, puzzle.run.cur_node->order_cache, sizeof(cache)) == 0);
}

static t_probe_depth wanted;
static int positive_calls, negative_calls;

t_probe_result __real_probe_assumption(t_solver_state *, t_node_transition,
                                      int);
t_probe_result __real_probe_exclusion(t_solver_state *, t_node_transition,
                                     int);

t_probe_result __wrap_probe_assumption(t_solver_state *solver,
    t_node_transition next, int depth)
{
    assert(wanted.positive > 0 && depth == wanted.positive);
    ++positive_calls;
    return __real_probe_assumption(solver, next, depth);
}

t_probe_result __wrap_probe_exclusion(t_solver_state *solver,
    t_node_transition next, int depth)
{
    assert(wanted.negative > 0 && depth == wanted.negative);
    ++negative_calls;
    return __real_probe_exclusion(solver, next, depth);
}

/* Records dispatched methods and turns them into no-ops, keeping the real
 * scheduling and checkpoints. */
static int checking_schedule, dispatched[8], dispatch_count;
static unsigned int dispatched_sets[8];
/* Entropy the next dispatched lookahead run removes, as if it pruned. */
static int simulated_prune;

void __real_run_pruning_routine(t_solver_state *, const t_prune_routine_cfg *,
                                int, unsigned int);

void __wrap_run_pruning_routine(t_solver_state *solver,
    const t_prune_routine_cfg *config, int method, unsigned int set)
{
    if (!checking_schedule)
    {
        __real_run_pruning_routine(solver, config, method, set);
        return;
    }
    assert(dispatch_count < 8);
    if (method == PRUNE_D1 && simulated_prune > 0)
    {
        /* Its clocks restarted before the run: as if it removed that much
         * global entropy and that many candidates of every value. */
        solver->run.cur_node->domain.remaining_entropy -= simulated_prune;
        for (int v = 0; v < solver->run.size; ++v)
            solver->run.cur_node->sched_marks.val_entropy[v] += simulated_prune;
        /* ... and changed every line since propagation last ran there. */
        for (int l = 0; l < 2 * solver->run.size; ++l)
            solver->run.cur_node->sched_marks.dp_line[l] += simulated_prune;
        simulated_prune = 0;
    }
    dispatched_sets[dispatch_count] = set;
    dispatched[dispatch_count++] = method;
}

static void check_sides(int positive, int negative)
{
    t_lookahead_config config;
    memset(&puzzle, 0, sizeof(puzzle));
    assert(init_puzzle(&puzzle, 4, 0));
    /* Keep nested pruning from starting more probes during this trace. */
    puzzle.run.cur_node->tree.lookahead_depth = MAX_LOOKAHEAD_DEPTH - 1;
    memset(&config, 0, sizeof(config));
    config.passes = LOOKAHEAD_BOTH;
    config.depth.positive = positive;
    config.depth.negative = negative;
    wanted = config.depth;
    positive_calls = 0;
    negative_calls = 0;
    run_lookahead(&puzzle, &config, ALL_LINES);
    assert((positive_calls > 0) == (positive > 0));
    assert((negative_calls > 0) == (negative > 0));
    assert(!puzzle.run.cur_node->domain.is_invalid);
    free_solution_storage(&puzzle);
}

static void check_line_schedule(void)
{
    t_node_state *node;
    t_line_sched sched;
    int line;
    double unit;

    memset(&puzzle, 0, sizeof(puzzle));
    assert(init_puzzle(&puzzle, 4, 0));
    node = puzzle.run.cur_node;
    /* Root: every line is open and propagation is due everywhere. */
    compute_line_sched(node, &sched);
    sched.period = 10.0;
    assert(sched.open == ALL_LINES);
    assert(sched.total == node->domain.remaining_entropy);
    assert(due_lines(node, &sched, ALL_LINES) == ALL_LINES);
    for (line = 0; line < 8; ++line)
        assert(node->sched_marks.dp_total[line] == SCHED_MARK_UNSET
               && node->sched_marks.dp_line[line] == SCHED_MARK_UNSET);
    /* A resolved line has no entropy left and is closed. */
    assert(set_cell_val(&puzzle, 0, 1));
    assert(set_cell_val(&puzzle, 4, 2));
    assert(set_cell_val(&puzzle, 8, 3));
    compute_line_sched(node, &sched);
    assert(!(sched.open & 1u) && (sched.open & 2u));
    /* With the whole weight on the global term: due only once its drop
     * exceeds the period, and never on an idle line (its last run pruned
     * nothing) whose entropy has not changed since. */
    params(&puzzle)->cp_clock_line_share = 0.0;
    compute_line_sched(node, &sched);
    sched.period = 10.0;
    assert(sched.total_weight == 1.0 && sched.line_weight == 0.0);
    checkpoint_lines(node, &sched, ALL_LINES);
    assert(node->sched_marks.dp_idle == 0);
    assert(due_lines(node, &sched, ALL_LINES) == 0);
    node->sched_marks.dp_total[1] = sched.total + 11;
    /* A checkpoint alone does not make a line idle. */
    assert(due_lines(node, &sched, ALL_LINES) == 2u);
    mark_line_run(node, 1, 0);
    node->sched_marks.dp_total[1] = sched.total + 11;
    assert(node->sched_marks.dp_line[1] == sched.entropy[1]);
    assert(due_lines(node, &sched, ALL_LINES) == 0);
    /* A run that pruned leaves the line due by the clock. */
    mark_line_run(node, 1, 1);
    node->sched_marks.dp_total[1] = sched.total + 11;
    assert(due_lines(node, &sched, ALL_LINES) == 2u);
    mark_line_run(node, 1, 0);
    node->sched_marks.dp_line[1] = sched.entropy[1] + 1;
    node->sched_marks.dp_total[1] = sched.total + 10;
    assert(due_lines(node, &sched, ALL_LINES) == 0);
    node->sched_marks.dp_total[1] = sched.total + 11;
    assert(due_lines(node, &sched, ALL_LINES) == 2u);
    /* The candidate lines gate it. */
    assert(due_lines(node, &sched, ALL_LINES & ~2u) == 0);
    /* Checkpoints touch only the given lines. */
    node->sched_marks.dp_total[2] = sched.total + 20;
    node->sched_marks.dp_line[2] = sched.entropy[2] + 1;
    checkpoint_lines(node, &sched, 4u);
    assert(node->sched_marks.dp_total[2] == sched.total
           && node->sched_marks.dp_line[2] == sched.entropy[2]);
    assert(node->sched_marks.dp_total[1] == sched.total + 11);
    assert(due_lines(node, &sched, ALL_LINES) == 2u);
    /* With the whole weight on the line term, one unit of line entropy
     * counts max / line_max: both terms move alike when every cell loses the
     * same share of its entropy. */
    params(&puzzle)->cp_clock_line_share = 1.0;
    compute_line_sched(node, &sched);
    unit = (double)puzzle.run.max_entropy / line_max_entropy(node);
    assert(sched.total_weight == 0.0 && sched.line_weight == unit);
    sched.period = unit - 0.5;
    assert(due_lines(node, &sched, ALL_LINES) == 2u);
    sched.period = unit + 0.5;
    assert(due_lines(node, &sched, ALL_LINES) == 0);
    params(&puzzle)->cp_clock_line_share
        = solver_params_default()->cp_clock_line_share;
    /* The period is capped at CP_PERIOD_MAX_SHARE of the line's weighted
     * entropy at its last run: a period above what the line can still lose
     * would close it for good. Share 1 leaves the period as is. */
    params(&puzzle)->cp_clock_line_share = 0.0;
    params(&puzzle)->cp_period_max_share = 1.0;
    compute_line_sched(node, &sched);
    assert(sched.max_share == 1.0);
    checkpoint_lines(node, &sched, ALL_LINES);
    sched.period = 1e9;
    node->sched_marks.dp_total[1] = sched.total + 11;
    assert(due_lines(node, &sched, ALL_LINES) == 0);
    params(&puzzle)->cp_period_max_share = 0.5;
    compute_line_sched(node, &sched);
    sched.period = 1e9;
    /* Last-run entropy E against a drop of E - total: due once more than
     * half is gone, E > 2 * total. */
    node->sched_marks.dp_total[1] = 2 * sched.total + 1;
    assert(due_lines(node, &sched, ALL_LINES) == 2u);
    node->sched_marks.dp_total[1] = 2 * sched.total - 1;
    assert(due_lines(node, &sched, ALL_LINES) == 0);
    /* A short period still decides below the ceiling. */
    sched.period = 0.5;
    node->sched_marks.dp_total[1] = sched.total + 1;
    assert(due_lines(node, &sched, ALL_LINES) == 2u);
    /* Out-of-range shares are clamped. */
    params(&puzzle)->cp_period_max_share = 7.0;
    compute_line_sched(node, &sched);
    assert(sched.max_share == 1.0);
    params(&puzzle)->cp_period_max_share = -1.0;
    compute_line_sched(node, &sched);
    assert(sched.max_share == 0.0);
    params(&puzzle)->cp_clock_line_share
        = solver_params_default()->cp_clock_line_share;
    params(&puzzle)->cp_period_max_share
        = solver_params_default()->cp_period_max_share;
    free_solution_storage(&puzzle);
}

/* The lookahead's value clocks: per-value candidate drops and global drops,
 * split by LA_CLOCK_VALUE_SHARE, against its own period. */
static void check_value_schedule(void)
{
    t_node_state *node;
    t_solver_params *p;
    double per_candidate;
    int v;

    memset(&puzzle, 0, sizeof(puzzle));
    assert(init_puzzle(&puzzle, 4, 0));
    node = puzzle.run.cur_node;
    p = params(&puzzle);
    /* The clocks start at the empty grid: nothing is due, even at period 0. */
    for (v = 0; v < 4; ++v)
        assert(node->sched_marks.val_entropy[v] == 16
               && value_entropy(node, v) == 16
               && node->sched_marks.val_total[v] == node->domain.remaining_entropy);
    assert(due_values(node, 0.0) == 0);
    /* All weight on the global term: a global drop of size * x counts x. */
    p->la_clock_value_share = 0.0;
    node->sched_marks.val_total[3] = node->domain.remaining_entropy + 40;
    assert(due_values(node, 9.5) == 8u);
    assert(due_values(node, 10.5) == 0);
    node->sched_marks.val_total[3] = node->domain.remaining_entropy;
    /* All weight on the value term: one candidate counts max / size^3. */
    p->la_clock_value_share = 1.0;
    per_candidate = (double)puzzle.run.max_entropy / 64;
    node->sched_marks.val_entropy[2] = 17;
    assert(due_values(node, per_candidate - 0.5) == 4u);
    assert(due_values(node, per_candidate + 0.5) == 0);
    /* Restarting a clock touches only the given values. */
    node->sched_marks.val_entropy[1] = 18;
    node->sched_marks.val_total[2] = 7;
    mark_values(node, 4u);
    assert(node->sched_marks.val_entropy[2] == 16
           && node->sched_marks.val_total[2] == node->domain.remaining_entropy);
    assert(node->sched_marks.val_entropy[1] == 18);
    p->la_clock_value_share = solver_params_default()->la_clock_value_share;
    free_solution_storage(&puzzle);
}

/* Lets every method run in bucket b, whatever the entropy. */
static void save_min_entropy(int b, int *saved)
{
    int method;

    for (method = 0; method < PRUNE_METHOD_COUNT; ++method)
    {
        saved[method] = tables(&puzzle)->prune_min_entropy[method][b];
        tables(&puzzle)->prune_min_entropy[method][b] = 0;
    }
}

static void restore_min_entropy(int b, const int *saved)
{
    int method;

    for (method = 0; method < PRUNE_METHOD_COUNT; ++method)
        tables(&puzzle)->prune_min_entropy[method][b] = saved[method];
}

/* Any line-support run restarts the propagation clock of its line once its
 * prunings are applied, so its own prunings never make it due again; a
 * line the entropy limits reject keeps its clock. */
static void check_dp_run_resets_clock(void)
{
    t_constr_limits limits = {0.0, 1.0, 0};
    t_line_sched sched;
    int before, marks[4], v;

    memset(&puzzle, 0, sizeof(puzzle));
    assert(init_puzzle(&puzzle, 4, 0));
    puzzle.run.constraint_pairs[1].fwd_val = 4;
    before = line_entropy(puzzle.run.cur_node, 1);
    for (v = 0; v < 4; ++v)
        marks[v] = puzzle.run.cur_node->sched_marks.val_entropy[v];
    limits.global_min_entropy = INT_MAX;
    process_constraint(&puzzle, 1, 4, &limits);
    assert(puzzle.run.cur_node->sched_marks.dp_total[1] == SCHED_MARK_UNSET);
    limits.global_min_entropy = 0;
    process_constraint(&puzzle, 1, 4, &limits);
    assert(line_entropy(puzzle.run.cur_node, 1) < before);
    assert(puzzle.run.cur_node->sched_marks.dp_total[1]
           == puzzle.run.cur_node->domain.remaining_entropy);
    compute_line_sched(puzzle.run.cur_node, &sched);
    sched.period = 0.0;
    assert(!(due_lines(puzzle.run.cur_node, &sched, ALL_LINES) & 2u));
    /* The lookahead's clocks are untouched: the pruning counts towards them. */
    for (v = 0; v < 4; ++v)
        assert(puzzle.run.cur_node->sched_marks.val_entropy[v] == marks[v]);
    free_solution_storage(&puzzle);
}

/* One method per step, propagation before the lookahead, at a zero period:
 * methods rerun while they are due, then the search branches. */
static void check_pruning_before_branch(int depth)
{
    t_search_frame frame;
    t_node_state *node;
    int d = 0, i, b = depth * DEPTH_STRIDE, count = 0;
    int saved_min[PRUNE_METHOD_COUNT];
    double saved[4];
    t_node_count visited;
    t_probe_depth probe = get_probe_depth(PRUNE_D1, 0);

    memset(&puzzle, 0, sizeof(puzzle));
    memset(&frame, 0, sizeof(frame));
    assert(init_puzzle(&puzzle, 4, 0));
    init_sol_info(&frame.node_sols, 1, 0);
    node = puzzle.run.cur_node;
    node->tree.depth = depth;
    /* Only line 0 carries a clue: propagation's only line. */
    puzzle.run.constraint_pairs[0].fwd_val = 2;
    b += puzzle.run.squared_size - node->domain.num_unset;
    save_min_entropy(b, saved_min);
    /* The value term drives the value clocks below, whatever the default. */
    params(&puzzle)->la_clock_value_share = 1.0;
    saved[0] = tables(&puzzle)->period_coef_scale[b];
    saved[1] = tables(&puzzle)->la_period_coef_scale[b];
    saved[2] = tables(&puzzle)->constr_local_min_entropy[b];
    saved[3] = tables(&puzzle)->constr_local_max_entropy[b];
    tables(&puzzle)->period_coef_scale[b] = 0;
    tables(&puzzle)->la_period_coef_scale[b] = 0;
    tables(&puzzle)->constr_local_min_entropy[b] = 0.0;
    tables(&puzzle)->constr_local_max_entropy[b] = 1.0;
    visited = puzzle.run.nodes_visited;
    /* As if propagation had pruned every value, so the lookahead is due. */
    for (i = 0; i < 4; ++i)
        node->sched_marks.val_entropy[i] = value_entropy(node, i) + 1000;
    checking_schedule = 1;
    dispatch_count = 0;
    assert(check_search_frame(&puzzle, &d, 0, &frame) == SEARCH_CONTINUE);
    assert(dispatch_count == 1 && dispatched[0] == PRUNE_CONSTR);
    assert(dispatched_sets[0] == 1u);
    assert(node->sched_marks.dp_total[0] == node->domain.remaining_entropy);
    count = 1;
    if (probe.positive > 0 || probe.negative > 0)
    {
        /* The lookahead prunes: its clocks restarted before the run, so the
         * pruning counts towards its next run, and propagation is due again
         * first. */
        simulated_prune = 1000;
        assert(check_search_frame(&puzzle, &d, 0, &frame) == SEARCH_CONTINUE);
        assert(dispatch_count == 2 && dispatched[1] == PRUNE_D1);
        assert(dispatched_sets[1] == 0xfu);
        for (i = 0; i < 4; ++i)
            assert(node->sched_marks.val_entropy[i] == value_entropy(node, i) + 1000);
        assert(check_search_frame(&puzzle, &d, 0, &frame) == SEARCH_CONTINUE);
        assert(dispatch_count == 3 && dispatched[2] == PRUNE_CONSTR);
        assert(dispatched_sets[2] == 1u);
        assert(check_search_frame(&puzzle, &d, 0, &frame) == SEARCH_CONTINUE);
        assert(dispatch_count == 4 && dispatched[3] == PRUNE_D1);
        assert(dispatched_sets[3] == 0xfu);
        /* A run that pruned nothing leaves the lookahead not due. */
        for (i = 0; i < 4; ++i)
            assert(node->sched_marks.val_entropy[i] == value_entropy(node, i));
        count = 4;
    }
    assert(check_search_frame(&puzzle, &d, 0, &frame) == SEARCH_PROCEED_TO_BRANCH);
    assert(dispatch_count == count);
    assert(node->sched_marks.dp_total[1] == SCHED_MARK_UNSET);
    assert(puzzle.run.nodes_visited == visited);
    checking_schedule = 0;
    restore_min_entropy(b, saved_min);
    tables(&puzzle)->period_coef_scale[b] = saved[0];
    tables(&puzzle)->la_period_coef_scale[b] = saved[1];
    tables(&puzzle)->constr_local_min_entropy[b] = saved[2];
    tables(&puzzle)->constr_local_max_entropy[b] = saved[3];
    params(&puzzle)->la_clock_value_share = solver_params_default()->la_clock_value_share;
    free_solution_storage(&puzzle);
}

/* Negative periods from env overrides act as 0: a run that
 * pruned nothing is not due again at the same node. */
static void check_negative_clamped(void)
{
    t_search_frame frame;
    t_node_state *node;
    double saved;
    int d = 0, b, saved_min[PRUNE_METHOD_COUNT], i;

    memset(&puzzle, 0, sizeof(puzzle));
    memset(&frame, 0, sizeof(frame));
    assert(init_puzzle(&puzzle, 4, 0));
    init_sol_info(&frame.node_sols, 1, 0);
    node = puzzle.run.cur_node;
    /* A negative lookahead period: after one no-op run, the step branches. */
    b = puzzle.run.squared_size - node->domain.num_unset;
    save_min_entropy(b, saved_min);
    saved = tables(&puzzle)->la_period_coef_scale[b];
    tables(&puzzle)->la_period_coef_scale[b] = -5.0;
    for (i = 0; i < 4; ++i)
        node->sched_marks.val_entropy[i] = value_entropy(node, i) + 1000;
    checking_schedule = 1;
    dispatch_count = 0;
    while (check_search_frame(&puzzle, &d, 0, &frame) == SEARCH_CONTINUE)
        assert(dispatch_count <= 1);
    checking_schedule = 0;
    restore_min_entropy(b, saved_min);
    tables(&puzzle)->la_period_coef_scale[b] = saved;
    free_solution_storage(&puzzle);
}

/* Local bounds of bucket 0 through init_prune_cfg, with no entropy floor. */
static void constr_cfg(t_prune_routine_cfg *config, double lo, double hi)
{
    tables(&puzzle)->constr_local_min_entropy[0] = lo;
    tables(&puzzle)->constr_local_max_entropy[0] = hi;
    init_prune_cfg(config, puzzle.run.cur_node, PRUNE_CONSTR, 0);
}

/* Visibility propagation admits a clued line at partial entropy only when
 * its ratio lies within fractional local bounds; init_prune_cfg must keep
 * them as doubles in cfg->constr. */
static void check_constr_lines(void)
{
    t_prune_routine_cfg config;
    t_grid_update updates[2];
    int saved[PRUNE_METHOD_COUNT];
    double saved_lo, saved_hi, ratio;

    memset(&puzzle, 0, sizeof(puzzle));
    assert(init_puzzle(&puzzle, 4, 0));
    puzzle.run.constraint_pairs[0].fwd_val = 2;
    updates[0].cell_idx = 0;
    updates[0].val = 4;
    updates[1].cell_idx = 1;
    updates[1].val = 3;
    update_domains(puzzle.run.cur_node, GRID_ASSIGN, updates, 2);
    assert(!puzzle.run.cur_node->domain.is_invalid);
    ratio = get_relative_constr_entropy(puzzle.run.cur_node, 0, puzzle.run.size);
    assert(ratio > 0.2 && ratio < 0.8);
    save_min_entropy(0, saved);
    saved_lo = tables(&puzzle)->constr_local_min_entropy[0];
    saved_hi = tables(&puzzle)->constr_local_max_entropy[0];
    constr_cfg(&config, 0.2, 0.8);
    assert(constr_lines(&puzzle, &config, ALL_LINES) == 1u);
    assert(constr_lines(&puzzle, &config, ALL_LINES & ~1u) == 0);
    constr_cfg(&config, (ratio + 0.8) / 2, 0.8);
    assert(constr_lines(&puzzle, &config, ALL_LINES) == 0);
    constr_cfg(&config, 0.2, (ratio + 0.2) / 2);
    assert(constr_lines(&puzzle, &config, ALL_LINES) == 0);
    tables(&puzzle)->constr_local_min_entropy[0] = saved_lo;
    tables(&puzzle)->constr_local_max_entropy[0] = saved_hi;
    restore_min_entropy(0, saved);
    free_solution_storage(&puzzle);
}

int main(void)
{
#ifdef CI_LOOKAHEAD_DEPTH
    const t_probe_depth expected[MAX_LOOKAHEAD_DEPTH][PRUNE_METHOD_COUNT] = {
        {{0, 0}, {2, 2}}, {{0, 0}, {2, 1}}, {{0, 0}, {1, 1}}};
#elif defined(MARKING_LOOKAHEAD_DEPTH)
    const t_probe_depth expected[MAX_LOOKAHEAD_DEPTH][PRUNE_METHOD_COUNT] = {
        {{0, 0}, {2, 1}}, {{0, 0}, {1, 0}}, {{0, 0}, {0, 0}}};
#else
    const t_probe_depth expected[MAX_LOOKAHEAD_DEPTH][PRUNE_METHOD_COUNT] = {
        {{0, 0}, {1, 0}}, {{0, 0}, {1, 0}}, {{0, 0}, {1, 0}}};
#endif
    t_prune_routine_cfg config;
    int nesting, method, positive, negative;

    assert(init_puzzle(&puzzle, 4, 0));
    for (nesting = 0; nesting <= MAX_LOOKAHEAD_DEPTH + 1; ++nesting)
    {
        puzzle.run.cur_node->tree.lookahead_depth = nesting;
        for (method = 0; method < PRUNE_METHOD_COUNT; ++method)
        {
            init_prune_cfg(&config, puzzle.run.cur_node, method, puzzle.run.size);
            positive = nesting < MAX_LOOKAHEAD_DEPTH ? expected[nesting][method].positive : 0;
            negative = nesting < MAX_LOOKAHEAD_DEPTH ? expected[nesting][method].negative : 0;
            assert(config.lookahead.depth.positive == positive);
            assert(config.lookahead.depth.negative == negative);
            if (positive == 0 && negative == 0)
                assert_skipped(&config.lookahead);
            config.lookahead.depth.positive = 0;
            config.lookahead.depth.negative = 0;
            assert_skipped(&config.lookahead);
            /* A nonzero depth cannot enable a direction excluded by passes. */
            config.lookahead.depth.negative = 1;
            config.lookahead.passes = LOOKAHEAD_POS;
            assert_skipped(&config.lookahead);
            config.lookahead.depth.positive = 1;
            config.lookahead.depth.negative = 0;
            config.lookahead.passes = LOOKAHEAD_NEG;
            assert_skipped(&config.lookahead);
        }
    }
    free_solution_storage(&puzzle);
    check_sides(1, 0);
    check_sides(0, 1);
    check_sides(2, 1);
    check_line_schedule();
    check_value_schedule();
    check_dp_run_resets_clock();
    check_pruning_before_branch(0);
    check_pruning_before_branch(1);
    check_negative_clamped();
    check_constr_lines();
    return 0;
}
