/* Probe depths per method and nesting, the line-centric pruning schedule and
 * its dispatch: per-line clocks, period-matrix cross terms, gates, one
 * method per step and branching only once no method is due; plus the local
 * entropy gate of visibility propagation on a clued line. */
#include <limits.h>
#include <assert.h>
#include <string.h>
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "pruning_configs.h"
#include "pruning_schedule.h"
#include "params_period_matrix.h"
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

    run_lookahead(&puzzle, config, ALL_LINES, 1);
    assert(puzzle.run.nodes_visited == visited);
    assert(memcmp(&before, puzzle.run.cur_node, sizeof(before)) == 0);
    assert(memcmp(&cache, puzzle.run.cur_node->order_cache, sizeof(cache)) == 0);
}

static t_probe_depth wanted;
static int positive_calls, negative_calls;
static int checking_extra;

t_probe_result __real_probe_assumption(t_solver_state *, t_node_transition,
                                      int, t_check_mode);
t_probe_result __real_probe_exclusion(t_solver_state *, t_node_transition,
                                     int, t_check_mode);

t_probe_result __wrap_probe_assumption(t_solver_state *solver,
    t_node_transition next, int depth, t_check_mode mode)
{
    if (checking_extra)
        assert(depth == (solver->run.cur_node->tree.lookahead_depth == 0 ? 3 : 1));
    else
        assert(wanted.positive > 0 && depth == wanted.positive);
    ++positive_calls;
    return __real_probe_assumption(solver, next, depth, mode);
}

t_probe_result __wrap_probe_exclusion(t_solver_state *solver,
    t_node_transition next, int depth, t_check_mode mode)
{
    assert(wanted.negative > 0 && depth == wanted.negative);
    ++negative_calls;
    return __real_probe_exclusion(solver, next, depth, mode);
}

/* Records dispatched methods and turns them into no-ops, keeping the real
 * scheduling and checkpoints. */
static int checking_schedule, dispatched[8], dispatch_count;
static unsigned int dispatched_lines[8];

void __real_run_pruning_routine(t_solver_state *, const t_prune_routine_cfg *,
                                int, unsigned int);

void __wrap_run_pruning_routine(t_solver_state *solver,
    const t_prune_routine_cfg *config, int method, unsigned int lines)
{
    if (!checking_schedule)
    {
        __real_run_pruning_routine(solver, config, method, lines);
        return;
    }
    assert(dispatch_count < 8);
    dispatched_lines[dispatch_count] = lines;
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
    config.check_mode = g_check_constr;
    config.depth.positive = positive;
    config.depth.negative = negative;
    wanted = config.depth;
    positive_calls = 0;
    negative_calls = 0;
    run_lookahead(&puzzle, &config, ALL_LINES, 1);
    assert((positive_calls > 0) == (positive > 0));
    assert((negative_calls > 0) == (negative > 0));
    assert(!puzzle.run.cur_node->domain.is_invalid);
    free_solution_storage(&puzzle);
}

static void set_matrix(double diagonal, double cross)
{
    double *const cells[PRUNE_METHOD_COUNT][PRUNE_METHOD_COUNT] = {
        {&params(&puzzle)->period_matrix_constr_constr, &params(&puzzle)->period_matrix_constr_d1,
         &params(&puzzle)->period_matrix_constr_d3},
        {&params(&puzzle)->period_matrix_d1_constr, &params(&puzzle)->period_matrix_d1_d1,
         &params(&puzzle)->period_matrix_d1_d3},
        {&params(&puzzle)->period_matrix_d3_constr, &params(&puzzle)->period_matrix_d3_d1,
         &params(&puzzle)->period_matrix_d3_d3}};
    int t, s;

    for (t = 0; t < PRUNE_METHOD_COUNT; ++t)
        for (s = 0; s < PRUNE_METHOD_COUNT; ++s)
            *cells[t][s] = (t == s) ? diagonal : cross;
}

static t_level_query level_query(int method, int level)
{
    t_level_query q = {method, 0, level};

    return (q);
}

/*
 * Priority cascade on line 1 of D1 (matrix: diagonal 2, D1 after CONSTR 0.5,
 * period 10, so the level-0 own wait is 20). Level L waits (1 + P1 [+ P2])
 * times as long on a progress that mixes the global and the line drop.
 */
static void check_priority_levels(t_node_state *node, t_line_sched *sched)
{
    t_solver_params *p = params(&puzzle);

    p->prune_priority_p1_d1 = 1.0;  /* level 1: own wait 40, cross 10 */
    p->prune_priority_p2_d1 = 2.0;  /* level 2: own wait 80, cross 20 */
    /* Defaults (level weights 0): only level 0 is reachable, as today. */
    node->sched_marks.total[PRUNE_D1][1] = sched->total + 1000;
    node->sched_marks.total[PRUNE_CONSTR][1] = sched->total + 1000;
    p->sched_total_weight_l1 = p->sched_total_weight_l2 = 0.0;
    p->sched_local_weight_l1 = p->sched_local_weight_l2 = 0.0;
    compute_line_sched(node, sched);
    sched->period = 10.0;
    assert(level_lines(node, sched, ALL_LINES, level_query(PRUNE_D1, 0)) == 2u);
    assert(level_lines(node, sched, ALL_LINES, level_query(PRUNE_D1, 1)) == 0);
    assert(level_lines(node, sched, ALL_LINES, level_query(PRUNE_D1, 2)) == 0);
    /* Global weight 1: the global drop decides the levels. */
    p->sched_total_weight_l1 = p->sched_total_weight_l2 = 1.0;
    compute_line_sched(node, sched);
    sched->period = 10.0;
    node->sched_marks.total[PRUNE_D1][1] = sched->total + 41;
    node->sched_marks.total[PRUNE_CONSTR][1] = sched->total + 41;
    assert(level_lines(node, sched, ALL_LINES, level_query(PRUNE_D1, 1)) == 2u);
    assert(level_lines(node, sched, ALL_LINES, level_query(PRUNE_D1, 2)) == 0);
    node->sched_marks.total[PRUNE_D1][1] = sched->total + 80;
    assert(level_lines(node, sched, ALL_LINES, level_query(PRUNE_D1, 2)) == 0);
    node->sched_marks.total[PRUNE_D1][1] = sched->total + 81;
    assert(level_lines(node, sched, ALL_LINES, level_query(PRUNE_D1, 2)) == 2u);
    /* The cross term scales too: CONSTR ran 15 ago, below the level-2 20. */
    node->sched_marks.total[PRUNE_CONSTR][1] = sched->total + 15;
    assert(level_lines(node, sched, ALL_LINES, level_query(PRUNE_D1, 2)) == 0);
    assert(level_lines(node, sched, ALL_LINES, level_query(PRUNE_D1, 1)) == 2u);
    /* Line-only level: global weight 0, the line drop alone counts. */
    node->sched_marks.total[PRUNE_CONSTR][1] = sched->total + 1000;
    p->sched_total_weight_l2 = 0.0;
    compute_line_sched(node, sched);  /* the step reads the weights once */
    sched->period = 10.0;
    assert(level_lines(node, sched, ALL_LINES, level_query(PRUNE_D1, 2)) == 0);
    p->sched_local_weight_l2 = 1.0;
    compute_line_sched(node, sched);
    sched->period = 10.0;
    node->sched_marks.line[PRUNE_D1][1] = sched->entropy[1] + 11;
    node->sched_marks.line[PRUNE_CONSTR][1] = sched->entropy[1] + 11;
    /* 2N * 1 * 11 = 88 > 80 for a size-4 board. */
    assert(level_lines(node, sched, ALL_LINES, level_query(PRUNE_D1, 2)) == 2u);
    /* A line where D1 never ran is level 0 at most. */
    node->sched_marks.total[PRUNE_D1][1] = SCHED_MARK_UNSET;
    assert(level_lines(node, sched, ALL_LINES, level_query(PRUNE_D1, 2)) == 0);
    assert(level_lines(node, sched, ALL_LINES, level_query(PRUNE_D1, 0)) == 2u);
    p->prune_priority_p1_d1 = solver_params_default()->prune_priority_p1_d1;
    p->prune_priority_p2_d1 = solver_params_default()->prune_priority_p2_d1;
    p->sched_total_weight_l1 = p->sched_total_weight_l2 = 0.0;
    p->sched_local_weight_l1 = p->sched_local_weight_l2 = 0.0;
}

static void check_line_schedule(void)
{
    t_node_state *node;
    t_line_sched sched;
    double saved_weight;
    int line, method, potential;

    memset(&puzzle, 0, sizeof(puzzle));
    assert(init_puzzle(&puzzle, 4, 0));
    node = puzzle.run.cur_node;
    saved_weight = params(&puzzle)->sched_local_weight;
    /* Root: every line is open and every method is due everywhere. */
    compute_line_sched(node, &sched);
    sched.period = 10.0;
    assert(sched.open == ALL_LINES);
    for (method = 0; method < PRUNE_METHOD_COUNT; ++method)
        assert(due_lines(node, &sched, method, ALL_LINES) == ALL_LINES);
    /* Potential: global entropy plus 2N * weight * line entropy. */
    params(&puzzle)->sched_local_weight = 0.0;
    compute_line_sched(node, &sched);
    for (line = 0; line < 8; ++line)
        assert(sched.potential[line] == node->domain.remaining_entropy);
    params(&puzzle)->sched_local_weight = 1.0;
    compute_line_sched(node, &sched);
    potential = sched.potential[0];
    assert(potential > node->domain.remaining_entropy);
    /* A resolved line has no entropy left and is closed. */
    assert(set_cell_val(&puzzle, 0, 1));
    assert(set_cell_val(&puzzle, 4, 2));
    assert(set_cell_val(&puzzle, 8, 3));
    compute_line_sched(node, &sched);
    assert(!(sched.open & 1u) && (sched.open & 2u));
    assert(sched.potential[0] == node->domain.remaining_entropy);
    /* Own clock: due only once the drop exceeds period * diagonal. */
    set_matrix(2.0, 0.0);
    sched.period = 10.0;
    for (method = 0; method < PRUNE_METHOD_COUNT; ++method)
        checkpoint_lines(node, &sched, method, ALL_LINES);
    assert(due_lines(node, &sched, PRUNE_D1, ALL_LINES) == 0);
    node->sched_marks.total[PRUNE_D1][1] = sched.total + 20;
    assert(due_lines(node, &sched, PRUNE_D1, ALL_LINES) == 0);
    node->sched_marks.total[PRUNE_D1][1] = sched.total + 21;
    assert(due_lines(node, &sched, PRUNE_D1, ALL_LINES) == 2u);
    /* Clocks are independent per method and line, and gates are honoured. */
    assert(due_lines(node, &sched, PRUNE_CONSTR, ALL_LINES) == 0);
    assert(due_lines(node, &sched, PRUNE_D1, ALL_LINES & ~2u) == 0);
    /* Cross term: D1 also waits period * M[D1][CONSTR] after CONSTR ran. */
    params(&puzzle)->period_matrix_d1_constr = 0.5;
    assert(due_lines(node, &sched, PRUNE_D1, ALL_LINES) == 0);
    node->sched_marks.total[PRUNE_CONSTR][1] = sched.total + 5;
    assert(due_lines(node, &sched, PRUNE_D1, ALL_LINES) == 2u);
    /* Checkpoints touch only the given lines of the given method. */
    checkpoint_lines(node, &sched, PRUNE_D1, 2u);
    assert(node->sched_marks.total[PRUNE_D1][1] == sched.total);
    assert(node->sched_marks.line[PRUNE_D1][1] == sched.entropy[1]);
    assert(node->sched_marks.total[PRUNE_CONSTR][1] == sched.total + 5);
    check_priority_levels(node, &sched);
    /* Back to a plain matrix; later checks set a period of 0. */
    params(&puzzle)->sched_local_weight = saved_weight;
    set_matrix(3.0, 0.25);
    params(&puzzle)->period_matrix_d3_d3 = 6.0;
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

/* Any line-support run restarts the propagation clock of its line; a line
 * the entropy limits reject keeps its clock. */
static void check_dp_run_resets_clock(void)
{
    t_constr_limits limits = {0.0, 1.0, 0};
    int before, before_total, before_line;

    memset(&puzzle, 0, sizeof(puzzle));
    assert(init_puzzle(&puzzle, 4, 0));
    puzzle.run.constraint_pairs[1].fwd_val = 4;
    before = line_potential(puzzle.run.cur_node, 1);
    before_total = puzzle.run.cur_node->domain.remaining_entropy;
    before_line = line_entropy(puzzle.run.cur_node, 1);
    limits.global_min_entropy = INT_MAX;
    process_constraint(&puzzle, 1, 4, &limits);
    assert(puzzle.run.cur_node->sched_marks.total[PRUNE_CONSTR][1] == SCHED_MARK_UNSET);
    limits.global_min_entropy = 0;
    process_constraint(&puzzle, 1, 4, &limits);
    assert(puzzle.run.cur_node->sched_marks.total[PRUNE_CONSTR][1] == before_total);
    assert(puzzle.run.cur_node->sched_marks.line[PRUNE_CONSTR][1] == before_line);
    assert(line_potential(puzzle.run.cur_node, 1) < before);
    assert(puzzle.run.cur_node->sched_marks.total[PRUNE_D1][1] == SCHED_MARK_UNSET);
    free_solution_storage(&puzzle);
}

static int expected_methods(int *methods)
{
    int count = 0, method;

    /* Clue-free puzzles never schedule visibility propagation. */
    for (method = PRUNE_D1; method < PRUNE_METHOD_COUNT; ++method)
    {
        t_probe_depth depth = get_probe_depth(method, 0);
        if (depth.positive > 0 || depth.negative > 0)
            methods[count++] = method;
    }
    return count;
}

/* One method per step in precedence order, each once, then branching. */
static void check_pruning_before_branch(int depth)
{
    t_search_frame frame;
    int d = 0, i, b = depth * DEPTH_STRIDE, expected[PRUNE_METHOD_COUNT], count;
    int saved_depth_min[PRUNE_METHOD_COUNT];
    double saved_depth_scale, saved_depth_unset;
    t_node_count visited;

    memset(&puzzle, 0, sizeof(puzzle));
    memset(&frame, 0, sizeof(frame));
    assert(init_puzzle(&puzzle, 4, 0));
    init_sol_info(&frame.node_sols, 1, 0);
    puzzle.run.cur_node->tree.depth = depth;
    b += puzzle.run.squared_size - puzzle.run.cur_node->domain.num_unset;
    save_min_entropy(b, saved_depth_min);
    saved_depth_scale = tables(&puzzle)->period_coef_scale[b];
    saved_depth_unset = tables(&puzzle)->period_coef_unset[b];
    tables(&puzzle)->period_coef_scale[b] = tables(&puzzle)->period_coef_unset[b] = 0;
    visited = puzzle.run.nodes_visited;
    count = expected_methods(expected);
    checking_schedule = 1;
    dispatch_count = 0;
    for (i = 0; i < count; ++i)
    {
        assert(check_search_frame(&puzzle, &d, 0, &frame) == SEARCH_CONTINUE);
        assert(dispatch_count == i + 1 && dispatched[i] == expected[i]);
        assert(dispatched_lines[i] == ALL_LINES);
        assert(puzzle.run.cur_node->sched_marks.total[expected[i]][0]
               < SCHED_MARK_UNSET);
    }
    /* A no-op run consumed its own clock; nothing else is due. */
    assert(check_search_frame(&puzzle, &d, 0, &frame) == SEARCH_PROCEED_TO_BRANCH);
    assert(dispatch_count == count);
    assert(puzzle.run.cur_node->sched_marks.total[PRUNE_CONSTR][0] == SCHED_MARK_UNSET);
    assert(puzzle.run.nodes_visited == visited);
    checking_schedule = 0;
    restore_min_entropy(b, saved_depth_min);
    tables(&puzzle)->period_coef_scale[b] = saved_depth_scale;
    tables(&puzzle)->period_coef_unset[b] = saved_depth_unset;
    free_solution_storage(&puzzle);
}

static void check_extra_dispatch(void)
{
#ifdef MARKING_LOOKAHEAD_DEPTH
    t_line_sched sched;
    double saved_scale, saved_unset;
    int saved_min[PRUNE_METHOD_COUNT], b, line;
    memset(&puzzle, 0, sizeof(puzzle));
    assert(init_puzzle(&puzzle, 4, 0));
    set_cell_invalid(&puzzle, 0, 4);
    b = puzzle.run.cur_node->tree.depth * DEPTH_STRIDE
        + puzzle.run.squared_size - puzzle.run.cur_node->domain.num_unset;
    save_min_entropy(b, saved_min);
    saved_scale = tables(&puzzle)->period_coef_scale[b];
    saved_unset = tables(&puzzle)->period_coef_unset[b];
    tables(&puzzle)->period_coef_scale[b] = 0;
    tables(&puzzle)->period_coef_unset[b] = 0;
    /* D1 has just run everywhere, so the deeper method is next. */
    compute_line_sched(puzzle.run.cur_node, &sched);
    checkpoint_lines(puzzle.run.cur_node, &sched, PRUNE_D1, ALL_LINES);
    positive_calls = 0;
    negative_calls = 0;
    wanted.negative = 0;
    checking_extra = 1;
    assert(prune_strat_depth_bucket(&puzzle, b) == 1);
    checking_extra = 0;
    restore_min_entropy(b, saved_min);
    tables(&puzzle)->period_coef_scale[b] = saved_scale;
    tables(&puzzle)->period_coef_unset[b] = saved_unset;
    assert(positive_calls > 0 && negative_calls == 0);
    assert(!puzzle.run.cur_node->domain.is_invalid);
    assert(puzzle.run.cur_node->lookahead_ctx == NULL);
    for (line = 0; line < 8; ++line)
        assert(puzzle.run.cur_node->sched_marks.total[PRUNE_D3][line] == sched.total
               && puzzle.run.cur_node->sched_marks.line[PRUNE_D3][line] == sched.entropy[line]);
    free_solution_storage(&puzzle);
#endif
}

/* Negative matrix entries and weights from env overrides act as 0. */
static void check_negative_clamped(void)
{
    t_node_state *node;
    t_line_sched sched;
    double saved_weight;

    memset(&puzzle, 0, sizeof(puzzle));
    assert(init_puzzle(&puzzle, 4, 0));
    node = puzzle.run.cur_node;
    saved_weight = params(&puzzle)->sched_local_weight;
    params(&puzzle)->sched_local_weight = -1.0;
    compute_line_sched(node, &sched);
    assert(sched.potential[0] == node->domain.remaining_entropy);
    /* A no-op run must not leave the method due at the same node. */
    set_matrix(-0.5, -0.5);
    sched.period = 10.0;
    assert(get_period_multiplier(params(&puzzle), PRUNE_D1, PRUNE_D1) == 0);
    checkpoint_lines(node, &sched, PRUNE_D1, ALL_LINES);
    assert(due_lines(node, &sched, PRUNE_D1, ALL_LINES) == 0);
    params(&puzzle)->sched_local_weight = saved_weight;
    set_matrix(3.0, 0.25);
    params(&puzzle)->period_matrix_d3_d3 = 6.0;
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
    assert(method_lines(&puzzle, &config, PRUNE_CONSTR, ALL_LINES) == 1u);
    assert(method_lines(&puzzle, &config, PRUNE_CONSTR, ALL_LINES & ~1u) == 0);
    constr_cfg(&config, (ratio + 0.8) / 2, 0.8);
    assert(method_lines(&puzzle, &config, PRUNE_CONSTR, ALL_LINES) == 0);
    constr_cfg(&config, 0.2, (ratio + 0.2) / 2);
    assert(method_lines(&puzzle, &config, PRUNE_CONSTR, ALL_LINES) == 0);
    tables(&puzzle)->constr_local_min_entropy[0] = saved_lo;
    tables(&puzzle)->constr_local_max_entropy[0] = saved_hi;
    restore_min_entropy(0, saved);
    free_solution_storage(&puzzle);
}

int main(void)
{
#ifdef CI_LOOKAHEAD_DEPTH
    const t_probe_depth expected[MAX_LOOKAHEAD_DEPTH][PRUNE_METHOD_COUNT] = {
        {{0, 0}, {1, 1}, {3, 3}}, {{0, 0}, {1, 1}, {2, 2}},
        {{0, 0}, {1, 1}, {0, 0}}};
#elif defined(MARKING_LOOKAHEAD_DEPTH)
    const t_probe_depth expected[MAX_LOOKAHEAD_DEPTH][PRUNE_METHOD_COUNT] = {
        {{0, 0}, {1, 1}, {3, 0}}, {{0, 0}, {1, 0}, {0, 0}},
        {{0, 0}, {0, 0}, {0, 0}}};
#else
    const t_probe_depth expected[MAX_LOOKAHEAD_DEPTH][PRUNE_METHOD_COUNT] = {
        {{0, 0}, {1, 1}, {0, 0}}, {{0, 0}, {1, 1}, {0, 0}},
        {{0, 0}, {1, 1}, {0, 0}}};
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
    check_dp_run_resets_clock();
    check_extra_dispatch();
    check_pruning_before_branch(0);
    check_pruning_before_branch(1);
    check_negative_clamped();
    check_constr_lines();
    return 0;
}
