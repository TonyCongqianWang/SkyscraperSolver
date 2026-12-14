#include <assert.h>
#include <limits.h>
#include <string.h>
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "solution_storage.h"
#include "node_selection_cache.h"
#include "node_selection_transition.h"
#include "node_selection_score.h"
#include "grid_interface.h"
#include "strategy_routing.h"
#include "params_cache_period.h"
#include "params_access.h"
#include "puzzle_solver.h"
#include "node_selection_eval.h"

static t_solver_state puzzle;
static t_node_select_config config;

/* A fresh puzzle on the same instance configuration, which the tests
 * write before calling this. */
static void reset(void)
{
    t_solver_config kept = puzzle.config;
    int i;
    memset(&puzzle, 0, sizeof(puzzle));
    puzzle.config = kept;
    memset(&config, 0, sizeof(config));
    init_puzzle(&puzzle, 4, 1);
    config.criterion = SELECT_MAX;
    for (i = 0; i < ORDER_REFRESH_COUNT; i++)
        config.refresh_period[i] = INT_MAX;
    build_node_order(&puzzle, &config);
}

/* Sorted by score, ties by the line entropy of the row and column. */
static void assert_sorted(const t_node_order *cache, t_selection_criterion criterion)
{
    const t_node_transition *e = cache->items.entries;
    int i;

    for (i = 1; i < cache->items.count; i++)
    {
        if (e[i - 1].score == e[i].score)
            assert(e[i - 1].line_entropy <= e[i].line_entropy);
        else if (criterion == SELECT_MAX)
            assert(e[i - 1].score > e[i].score);
        else
            assert(e[i - 1].score < e[i].score);
    }
}

/* A rescore updates scores in place and leaves the order to the sort. */
static void test_rescore_does_not_reorder_or_recollect(void)
{
    t_node_order *cache;
    t_node_transition before[MAX_TRANSITIONS];
    int compact_stamp;
    int sort_stamp;
    int count;
    int changed;
    int i;
    reset();
    cache = puzzle.run.cur_node->order_cache;
    assert_sorted(cache, SELECT_MAX);
    set_cell_invalid(&puzzle, 5, 2);
    set_cell_invalid(&puzzle, 6, 3);
    count = cache->items.count;
    memcpy(before, cache->items.entries, sizeof(before));
    compact_stamp = cache->state.refresh_entropy[ORDER_COMPACT];
    sort_stamp = cache->state.refresh_entropy[ORDER_SORT];
    config.refresh_period[ORDER_RESCORE] = 0;
    rebuild_cache_if_stale(&puzzle, &config, 1);
    assert(cache->items.count == count && cache->state.order_dirty);
    changed = 0;
    for (i = 0; i < count; i++)
    {
        assert(cache->items.entries[i].cell_idx == before[i].cell_idx);
        assert(cache->items.entries[i].cell_val == before[i].cell_val);
        changed += cache->items.entries[i].score != before[i].score
            || cache->items.entries[i].line_entropy != before[i].line_entropy;
    }
    assert(changed > 0);
    assert(cache->state.refresh_entropy[ORDER_SORT] == sort_stamp);
    assert(cache->state.refresh_entropy[ORDER_COMPACT] == compact_stamp);
    config.refresh_period[ORDER_RESCORE] = INT_MAX;
    config.refresh_period[ORDER_SORT] = 0;
    rebuild_cache_if_stale(&puzzle, &config, 1);
    assert(!cache->state.order_dirty && cache->state.order_criterion == SELECT_MAX);
    assert_sorted(cache, SELECT_MAX);
    rescore_cache_entries(puzzle.run.cur_node, cache);
    assert(!cache->state.order_dirty);  /* Identical recomputation stays clean. */
    cache->state.refresh_entropy[ORDER_SORT] = puzzle.run.cur_node->domain.remaining_entropy + 1;
    rebuild_cache_if_stale(&puzzle, &config, 1);
    assert(cache->state.refresh_entropy[ORDER_SORT] == puzzle.run.cur_node->domain.remaining_entropy);
    assert(!cache->state.order_dirty);  /* A skipped sort still advances its clock. */
    config.criterion = SELECT_MIN;
    rebuild_cache_if_stale(&puzzle, &config, 1);
    assert(cache->state.order_criterion == SELECT_MIN);
    assert_sorted(cache, SELECT_MIN);
    config.criterion = SELECT_MAX;
    rebuild_cache_if_stale(&puzzle, &config, 1);
    assert(cache->state.order_criterion == SELECT_MAX);
    assert_sorted(cache, SELECT_MAX);
    free_solution_storage(&puzzle);
}

static void test_independent_compact_and_score_clocks(void)
{
    t_node_order *cache;
    int stamps[ORDER_REFRESH_COUNT];
    int old_count;
    int i;
    reset();
    cache = puzzle.run.cur_node->order_cache;
    old_count = cache->items.count;
    memcpy(stamps, cache->state.refresh_entropy, sizeof(stamps));
    set_cell_val(&puzzle, 0, 1);
    config.refresh_period[ORDER_COMPACT] = 0;
    rebuild_cache_if_stale(&puzzle, &config, 1);
    assert(cache->items.count < old_count);
    for (i = ORDER_RESCORE; i < ORDER_REFRESH_COUNT; i++)
        assert(cache->state.refresh_entropy[i] == stamps[i]);
    old_count = cache->items.count;
    cache->items.entries[0].score = -100;
    config.refresh_period[ORDER_COMPACT] = INT_MAX;
    config.refresh_period[ORDER_RESCORE] = 0;
    rebuild_cache_if_stale(&puzzle, &config, 1);
    assert(cache->items.count == old_count);
    assert(cache->items.entries[0].score != -100);
    assert(cache->state.refresh_entropy[ORDER_RESCORE] == puzzle.run.cur_node->domain.remaining_entropy);
    assert(cache->state.refresh_entropy[ORDER_SORT] == stamps[ORDER_SORT]);
    free_solution_storage(&puzzle);
}

static void test_child_refresh_preserves_parent_cache(void)
{
    t_node_order parent;
    reset();
    parent = *puzzle.run.cur_node->order_cache;
    puzzle.run.node_stack[1] = puzzle.run.node_stack[0];
    puzzle.run.cur_node = &puzzle.run.node_stack[1];
    puzzle.run.cur_node->tree.depth = 1;
    puzzle.run.node_stack_top = 1;
    set_cell_invalid(&puzzle, 5, 2);
    config.refresh_period[ORDER_RESCORE] = 0;
    rebuild_cache_if_stale(&puzzle, &config, 1);
    assert(puzzle.order_stack.top_idx == 2);
    assert(memcmp(&puzzle.order_stack.orders[1], &parent, sizeof(parent)) == 0);
    puzzle.run.cur_node = &puzzle.run.node_stack[0];
    puzzle.run.node_stack_top = 0;
    sync_cache_stacks(&puzzle);
    assert(puzzle.order_stack.top_idx == 1);
    assert(memcmp(puzzle.run.cur_node->order_cache, &parent, sizeof(parent)) == 0);
    free_solution_storage(&puzzle);
}

static void test_period_scales_are_size_specific(void)
{
    t_node_select_config other;
    double *controls[] = {&params(&puzzle)->sel_period_scale_le7, &params(&puzzle)->sel_compact_period_le7,
        &params(&puzzle)->sel_rescore_period_le7, &params(&puzzle)->sel_sort_period_le7,
        &params(&puzzle)->sel_period_scale_s8, &params(&puzzle)->sel_sort_period_s9};
    double saved[6];
    int i;

    /* Routing checks use fixtures rather than optimizer-controlled defaults. */
    for (i = 0; i < 6; i++)
    {
        saved[i] = *controls[i];
        *controls[i] = 1;
    }
    params(&puzzle)->sel_period_scale_s8 = 2.5;
    params(&puzzle)->sel_sort_period_s9 = 4.5;
    reset();
    puzzle.run.cur_node->domain.remaining_entropy = puzzle.run.max_entropy / 2;
    select_node_select_config(&puzzle, &config);
    params(&puzzle)->sel_period_scale_le7 = 2;
    params(&puzzle)->sel_sort_period_le7 = 3;
    select_node_select_config(&puzzle, &other);
    assert(other.refresh_period[ORDER_COMPACT] >= 2 * config.refresh_period[ORDER_COMPACT]);
    assert(other.refresh_period[ORDER_SORT] >= 3 * other.refresh_period[ORDER_COMPACT]);
    assert(other.refresh_period[ORDER_SORT] < 3 * other.refresh_period[ORDER_COMPACT] + 3);
    assert(get_sel_period_scale(params(&puzzle), 8) == 2.5);
    assert(get_cache_period_scale(params(&puzzle), 9, ORDER_SORT) == 4.5);
    puzzle.run.cur_node->domain.remaining_entropy = 1;
    params(&puzzle)->sel_period_scale_le7 = 16;
    params(&puzzle)->sel_sort_period_le7 = 16;
    select_node_select_config(&puzzle, &other);
    assert(other.refresh_period[ORDER_COMPACT] == INT_MAX);
    assert(other.refresh_period[ORDER_SORT] == INT_MAX);
    for (i = 0; i < 6; i++)
        *controls[i] = saved[i];
    free_solution_storage(&puzzle);
}

static void test_solution_counts_with_independent_reuse(void)
{
    double *scales[] = {&params(&puzzle)->sel_compact_period_le7, &params(&puzzle)->sel_rescore_period_le7,
        &params(&puzzle)->sel_sort_period_le7};
    int trial;
    int i;
    for (trial = 0; trial < 4; trial++)
    {
        memset(&puzzle, 0, sizeof(puzzle));
        init_puzzle(&puzzle, 4, 0);
        params(&puzzle)->sel_period_scale_le7 = trial == 0 ? 0 : 16;
        for (i = 0; i < ORDER_REFRESH_COUNT; i++)
            *scales[i] = trial < 2 ? 1 : 16;
        if (trial == 2)
            params(&puzzle)->sel_rescore_period_le7 = 0;
        if (trial == 3)
        {
            params(&puzzle)->sel_compact_period_le7 = 0;
        }
        solve_puzzle(&puzzle, -1);
        assert(puzzle.run.solutions_found == 576);
        free_solution_storage(&puzzle);
    }
    for (i = 0; i < ORDER_REFRESH_COUNT; i++)
        *scales[i] = 1;
    params(&puzzle)->sel_period_scale_le7 = 1;
}

static void assert_slots_unbuilt_above(int idx)
{
    while (++idx < MAX_STACK_DEPTH)
        assert(puzzle.order_stack.orders[idx].state.build_depth == -1);
}

static void test_sync_resets_every_slot_above_current(void)
{
    int d;
    reset();
    for (d = 1; d <= 3; d++)
    {
        puzzle.run.node_stack[d] = puzzle.run.node_stack[d - 1];
        puzzle.run.cur_node = &puzzle.run.node_stack[d];
        puzzle.run.cur_node->tree.depth = d;
        puzzle.run.node_stack_top = d;
        isolate_node_order(&puzzle);
    }
    assert(puzzle.order_stack.top_idx == 4);
    assert(puzzle.order_stack.built_top == 4);
    assert(puzzle.order_stack.orders[4].state.build_depth == 3);
    puzzle.run.cur_node = &puzzle.run.node_stack[1];
    puzzle.run.node_stack_top = 1;
    sync_cache_stacks(&puzzle);
    assert(puzzle.order_stack.top_idx == 2);
    assert(puzzle.order_stack.built_top == 2);
    assert(puzzle.order_stack.orders[2].state.build_depth == 1);
    assert_slots_unbuilt_above(2);
    /* Rebuilding a deeper slot raises the mark again. */
    puzzle.run.node_stack[2] = puzzle.run.node_stack[1];
    puzzle.run.cur_node = &puzzle.run.node_stack[2];
    puzzle.run.cur_node->tree.depth = 2;
    puzzle.run.node_stack_top = 2;
    isolate_node_order(&puzzle);
    assert(puzzle.order_stack.built_top == 3);
    puzzle.run.cur_node = &puzzle.run.node_stack[0];
    puzzle.run.node_stack_top = 0;
    sync_cache_stacks(&puzzle);
    assert(puzzle.order_stack.top_idx == 1);
    assert_slots_unbuilt_above(1);
    free_solution_storage(&puzzle);
}

int main(void)
{
    test_rescore_does_not_reorder_or_recollect();
    test_independent_compact_and_score_clocks();
    test_child_refresh_preserves_parent_cache();
    test_period_scales_are_size_specific();
    test_solution_counts_with_independent_reuse();
    test_sync_resets_every_slot_above_current();
    return 0;
}
