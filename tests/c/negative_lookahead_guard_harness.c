#include <assert.h>
#include <string.h>
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "lookahead_dive.h"
#include "prune_lookahead.h"
#include "solution_storage.h"
#include "solution_info.h"
#include "tree_search.h"
#include "search_context.h"
#include "search_result.h"
#include "grid_availability.h"
#include "node_selection.h"
#include "node_selection_transition.h"

static t_solver_state puzzle;

/* Value sets of the 4x4 grid: all values, and a marker for an outer scan. */
#define ALL_VALUES 0xffu
#define OUTER_VALUES 0x5au

/* Top-level probes per side since the last reset_puzzle. */
static int positive_probes, negative_probes;

t_probe_result __real_probe_assumption(t_solver_state *, t_node_transition,
                                      int, t_check_mode);
t_probe_result __real_probe_exclusion(t_solver_state *, t_node_transition,
                                     int, t_check_mode);

t_probe_result __wrap_probe_assumption(t_solver_state *solver,
    t_node_transition next, int depth, t_check_mode mode)
{
    ++positive_probes;
    return __real_probe_assumption(solver, next, depth, mode);
}

t_probe_result __wrap_probe_exclusion(t_solver_state *solver,
    t_node_transition next, int depth, t_check_mode mode)
{
    ++negative_probes;
    return __real_probe_exclusion(solver, next, depth, mode);
}

static void reset_puzzle(void)
{
    positive_probes = 0;
    negative_probes = 0;
    memset(&puzzle, 0, sizeof(puzzle));
    assert(init_puzzle(&puzzle, 4, 1));
}

static void test_block_nested_negative(void)
{
    t_node_transition tr;
    t_node_state before;
    t_node_count visited;

    reset_puzzle();
    init_node_transition(&tr);
    tr.cell_idx = 0;
    tr.cell_val = 1;
    puzzle.run.cur_node->tree.neg_lookahead_depth = 1;
    before = *puzzle.run.cur_node;
    visited = puzzle.run.nodes_visited;
    assert(probe_exclusion(&puzzle, tr, 2, g_check_constr).status == DIVE_SKIP);
    assert(memcmp(&before, puzzle.run.cur_node, sizeof(before)) == 0);
    assert(puzzle.run.nodes_visited == visited);
    free_solution_storage(&puzzle);
}

static void test_nested_dispatch_and_context_restore(void)
{
    t_lookahead_config cfg;
    t_lookahead_ctx outer;

    reset_puzzle();
    memset(&cfg, 0, sizeof(cfg));
    memset(&outer, 0, sizeof(outer));
    cfg.depth.positive = 1;
    cfg.depth.negative = 1;
    cfg.passes = LOOKAHEAD_BOTH;
    cfg.check_mode = g_check_constr;
    puzzle.run.cur_node->tree.neg_lookahead_depth = 1;
    puzzle.run.cur_node->search_policy.branch.eligibility = CANDIDATES_LOOKAHEAD;
    outer.values = OUTER_VALUES;
    puzzle.run.cur_node->search_policy.mode = SEARCH_LOOKAHEAD;
    puzzle.run.cur_node->lookahead_ctx = &outer;
    run_lookahead(&puzzle, &cfg, ALL_VALUES);
    assert(puzzle.run.cur_node->tree.neg_lookahead_depth == 1);
    assert(puzzle.run.cur_node->search_policy.branch.eligibility == CANDIDATES_LOOKAHEAD);
    assert(outer.values == OUTER_VALUES);
    assert(puzzle.run.cur_node->lookahead_ctx == &outer);
    assert(puzzle.run.cur_node->search_policy.mode == SEARCH_LOOKAHEAD);
    assert(cfg.passes == LOOKAHEAD_BOTH);
    /* The nested negative limit leaves only the positive side. */
    assert(positive_probes > 0 && negative_probes == 0);
    free_solution_storage(&puzzle);
}

static void test_nested_negative_side_skips_all_passes(void)
{
    t_lookahead_config cfg;
    t_node_order *cache;
    t_node_count visited;

    reset_puzzle();
    memset(&cfg, 0, sizeof(cfg));
    cfg.depth.positive = 1;
    cfg.depth.negative = 1;
    cfg.passes = LOOKAHEAD_NEG;
    cfg.check_mode = g_check_constr;
    puzzle.run.cur_node->tree.neg_lookahead_depth = 1;
    cache = puzzle.run.cur_node->order_cache;
    visited = puzzle.run.nodes_visited;
    run_lookahead(&puzzle, &cfg, ALL_VALUES);
    assert(cfg.passes == LOOKAHEAD_NEG);
    assert(puzzle.run.nodes_visited == visited);
    assert(cache == puzzle.run.cur_node->order_cache);
    assert(cache->items.count == 0);
    assert(positive_probes == 0 && negative_probes == 0);
    free_solution_storage(&puzzle);
}

static void test_subnode_runs_both_sides(void)
{
    t_lookahead_config cfg;
    t_node_order *cache;

    reset_puzzle();
    memset(&cfg, 0, sizeof(cfg));
    cfg.depth.positive = 1;
    cfg.depth.negative = 1;
    cfg.passes = LOOKAHEAD_BOTH;
    cfg.check_mode = g_check_constr;
    puzzle.run.cur_node->tree.lookahead_depth = 1;
    run_lookahead(&puzzle, &cfg, ALL_VALUES);
    cache = puzzle.run.cur_node->order_cache;
    assert(cache->items.count == 64);
    assert(positive_probes >= 64 && negative_probes >= 64);
    free_solution_storage(&puzzle);
}

static void test_regular_dfs_branching_allowed(void)
{
    t_search_frame frames[2];
    t_search_policy parent_policy;
    t_lookahead_ctx outer;
    int depth;

    reset_puzzle();
    memset(&outer, 0, sizeof(outer));
    puzzle.run.cur_node->lookahead_ctx = &outer;
    puzzle.run.cur_node->tree.neg_lookahead_depth = 1;
    puzzle.run.cur_node->tree.depth = 1;
    puzzle.run.cur_node->search_policy.limits.max_depth = 3;
    puzzle.run.cur_node->domain.remaining_entropy = 0;
    puzzle.run.cur_node->search_policy.branch.eligibility = CANDIDATES_VALID;
    outer.values = OUTER_VALUES;
    parent_policy = puzzle.run.cur_node->search_policy;
    init_sol_info(&frames[0].node_sols, 1, 0);
    frames[0].registered_start = puzzle.run.solutions_found;
    depth = 0;
    assert(process_search_frame(&puzzle, &depth, 0, frames) == SEARCH_CONTINUE);
    assert(depth == 1);
    assert(puzzle.run.cur_node == &puzzle.run.node_stack[1]);
    assert(puzzle.run.cur_node->tree.neg_lookahead_depth == 1);
    assert(puzzle.run.cur_node->search_policy.branch.eligibility
        == parent_policy.branch.eligibility);
    assert(puzzle.run.cur_node->lookahead_ctx == &outer);
    assert(outer.values == OUTER_VALUES);
    assert(puzzle.run.cur_node->search_policy.limits.max_depth
        == parent_policy.limits.max_depth);
    assert(puzzle.run.node_stack[0].search_policy.limits.max_solutions
        == parent_policy.limits.max_solutions);
    free_solution_storage(&puzzle);
}

static void test_probe_scope_and_leaf_states(void)
{
    t_node_state saved;
    t_search_scope scope;
    t_lookahead_ctx cursor;
    t_probe_request request;

    reset_puzzle();
    assert(classify_search_leaf(puzzle.run.cur_node) == LEAF_NONE);
    enter_lookahead(puzzle.run.cur_node, &cursor, ALL_VALUES, &scope);
    assert(puzzle.run.node_stack_top == 0);
    assert(puzzle.run.cur_node->search_policy.mode == SEARCH_LOOKAHEAD);
    assert(puzzle.run.cur_node->search_policy.branch.cache_refresh == CACHE_REFRESH_REQUIRED);
    assert(puzzle.run.cur_node->search_policy.branch.eligibility == CANDIDATES_LOOKAHEAD);
    assert(cursor.values == ALL_VALUES);
    init_node_transition(&request.next);
    request.next.cell_idx = 0;
    request.next.cell_val = 1;
    request.check_mode = g_check_constr;
    request.depth = -2;
    assert(enter_probe(&puzzle, &request, &saved));
    assert(puzzle.run.cur_node->tree.depth == saved.tree.depth + 1);
    assert(!is_valid_value(puzzle.run.cur_node, 0, 1));
    assert(puzzle.run.cur_node->search_policy.mode == SEARCH_DFS);
    assert(puzzle.run.cur_node->search_policy.branch.cache_refresh == CACHE_REFRESH_STALE);
    assert(puzzle.run.cur_node->search_policy.branch.eligibility == CANDIDATES_VALID);
    assert(puzzle.run.cur_node->lookahead_ctx == &cursor);
    assert(puzzle.run.cur_node->tree.neg_lookahead_depth == 1);
    assert(puzzle.run.cur_node->tree.lookahead_depth == 1);
    puzzle.run.cur_node->tree.depth = puzzle.run.cur_node->search_policy.limits.max_depth;
    assert(classify_search_leaf(puzzle.run.cur_node) == LEAF_DEPTH_LIMIT);
    puzzle.run.cur_node->domain.is_complete = 1;
    assert(classify_search_leaf(puzzle.run.cur_node) == LEAF_COMPLETE);
    puzzle.run.cur_node->domain.is_invalid = 1;
    assert(classify_search_leaf(puzzle.run.cur_node) == LEAF_INVALID);
    leave_probe(&puzzle, &saved);
    assert(memcmp(&saved, puzzle.run.cur_node, sizeof(saved)) == 0);
    leave_lookahead(puzzle.run.cur_node, &scope);
    assert(puzzle.run.cur_node->search_policy.mode == SEARCH_DFS);
    assert(puzzle.run.cur_node->search_policy.branch.eligibility == CANDIDATES_VALID);
    assert(puzzle.run.cur_node->lookahead_ctx == NULL);
    free_solution_storage(&puzzle);
}

static void test_eligibility_independent_of_cache_refresh(void)
{
    t_lookahead_ctx ctx;
    t_search_scope saved;
    t_node_order *cache;
    t_node_transition next;
    int stale_entropy;

    reset_puzzle();
    memset(&ctx, 0, sizeof(ctx));
    /* Only value 2, which entry 1 assigns, is scheduled. */
    enter_lookahead(puzzle.run.cur_node, &ctx, 1u << 1, &saved);
    cache = puzzle.run.cur_node->order_cache;
    cache->items.count = 2;
    cache->state.build_depth = 0;
    stale_entropy = puzzle.run.cur_node->domain.remaining_entropy + 1000000;
    cache->state.refresh_entropy[ORDER_COMPACT] = stale_entropy;
    cache->items.entries[0].cell_idx = 0;
    cache->items.entries[0].cell_val = 1;
    cache->items.entries[0].score = 100;
    cache->items.entries[1].cell_idx = 1;
    cache->items.entries[1].cell_val = 2;
    cache->items.entries[1].score = 50;
    puzzle.run.cur_node->search_policy.branch.eligibility = CANDIDATES_VALID;
    init_node_transition(&next);
    assert(try_select_transition(&puzzle, &next));
    assert(next.cell_idx == 0);
    assert(ctx.curr_index == 0);
    assert(cache->state.refresh_entropy[ORDER_COMPACT] == stale_entropy);
    puzzle.run.cur_node->search_policy.branch.eligibility = CANDIDATES_LOOKAHEAD;
    init_node_transition(&next);
    assert(try_select_transition(&puzzle, &next));
    assert(next.cell_idx == 1);
    assert(!try_select_transition(&puzzle, &next));
    assert(cache->state.refresh_entropy[ORDER_COMPACT] == stale_entropy);
    puzzle.run.cur_node->search_policy.branch.eligibility = CANDIDATES_VALID;
    puzzle.run.cur_node->search_policy.branch.cache_refresh = CACHE_REFRESH_STALE;
    assert(try_select_transition(&puzzle, &next));
    assert(cache->state.refresh_entropy[ORDER_COMPACT] == puzzle.run.cur_node->domain.remaining_entropy);
    assert(ctx.curr_index == 2);
    leave_lookahead(puzzle.run.cur_node, &saved);
    free_solution_storage(&puzzle);
}

static void test_nesting_limits(void)
{
    t_node_transition tr;
    t_node_state before;
    t_node_count visited;
    t_lookahead_config cfg;

    reset_puzzle();
    init_node_transition(&tr);
    tr.cell_idx = 0;
    tr.cell_val = 1;
    puzzle.run.cur_node->tree.lookahead_depth = MAX_LOOKAHEAD_DEPTH;
    before = *puzzle.run.cur_node;
    visited = puzzle.run.nodes_visited;
    assert(probe_assumption(&puzzle, tr, 1, g_check_constr).status == DIVE_SKIP);
    assert(probe_exclusion(&puzzle, tr, 1, g_check_constr).status == DIVE_SKIP);
    assert(memcmp(&before, puzzle.run.cur_node, sizeof(before)) == 0);
    assert(puzzle.run.nodes_visited == visited);
    memset(&cfg, 0, sizeof(cfg));
    cfg.passes = LOOKAHEAD_BOTH;
    cfg.depth.positive = 1;
    cfg.depth.negative = 1;
    cfg.check_mode = g_check_constr;
    run_lookahead(&puzzle, &cfg, ALL_VALUES);
    assert(puzzle.run.nodes_visited == visited);
    puzzle.run.cur_node->tree.lookahead_depth = MAX_LOOKAHEAD_DEPTH - 1;
    puzzle.run.cur_node->tree.neg_lookahead_depth = MAX_NEG_LOOKAHEAD_DEPTH;
    before = *puzzle.run.cur_node;
    assert(probe_exclusion(&puzzle, tr, 1, g_check_constr).status == DIVE_SKIP);
    assert(memcmp(&before, puzzle.run.cur_node, sizeof(before)) == 0);
    free_solution_storage(&puzzle);
}

int main(void)
{
    test_eligibility_independent_of_cache_refresh();
    test_probe_scope_and_leaf_states();
    test_nesting_limits();
    test_block_nested_negative();
    test_nested_dispatch_and_context_restore();
    test_nested_negative_side_skips_all_passes();
    test_subnode_runs_both_sides();
    test_regular_dfs_branching_allowed();
    return (0);
}
