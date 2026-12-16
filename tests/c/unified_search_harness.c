#include <assert.h>
#include <string.h>
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "tree_search.h"
#include "search_context.h"
#include "solution_info.h"
#include "solution_storage.h"
#include "node_selection_cache.h"
#include "node_selection_transition.h"

static t_solver_state puzzle;

static void reset(t_lookahead_config *config)
{
    memset(&puzzle, 0, sizeof(puzzle));
    assert(init_puzzle(&puzzle, 4, 1));
    memset(config, 0, sizeof(*config));
    config->depth.positive = 1;
    config->depth.negative = 1;
    config->passes = LOOKAHEAD_BOTH;
}

static void prepare(t_lookahead_ctx *ctx, t_search_scope *scope)
{
    t_node_select_config order;

    memset(&order, 0, sizeof(order));
    order.criterion = SELECT_MAX;
    rebuild_cache_if_stale(&puzzle, &order, 1);
    memset(ctx, 0, sizeof(*ctx));
    enter_lookahead(puzzle.run.cur_node, ctx, (1u << (2 * puzzle.run.size)) - 1,
                    scope);
}

static void test_frame_cursor_progress(void)
{
    t_lookahead_config config;
    t_lookahead_ctx ctx;
    t_search_scope scope;
    t_search_frame frames[1];
    t_node_transition first;
    int d;

    reset(&config);
    prepare(&ctx, &scope);
    memset(frames, 0, sizeof(frames));
    init_sol_info(&frames[0].node_sols, 1, 0);
    init_node_transition(&frames[0].next);
    frames[0].probe_config = &config;
    frames[0].probe_pass = LOOKAHEAD_POS;
    d = 0;
    assert(process_search_frame(&puzzle, &d, 0, frames) == SEARCH_CONTINUE);
    assert(!frames[0].node_sols.exhausted);
    assert(frames[0].node_sols.solutions_registered == 0);
    first = frames[0].next;
    /* Positive probes on the empty grid are line probes: no probe node. */
    assert(puzzle.run.lookahead_probes_count == 1);
    assert(puzzle.run.nodes_visited == 0);
    assert(process_search_frame(&puzzle, &d, 0, frames) == SEARCH_CONTINUE);
    assert(frames[0].next.cell_idx != first.cell_idx
        || frames[0].next.cell_val != first.cell_val);
    assert(puzzle.run.lookahead_probes_count == 2);
    assert(puzzle.run.nodes_visited == 0);
    assert(puzzle.run.main_nodes_visited == 0);
    assert(d == 0 && puzzle.run.node_stack_top == 0);
    assert(puzzle.run.cur_node == &puzzle.run.node_stack[0]);
    assert(puzzle.run.cur_node->tree.depth == 0);
    assert(puzzle.run.cur_node->search_policy.mode == SEARCH_LOOKAHEAD);
    assert(puzzle.run.cur_node->lookahead_ctx == &ctx);
    leave_lookahead(puzzle.run.cur_node, &scope);
    free_solution_storage(&puzzle);
}

static void test_complete_passes(void)
{
    t_lookahead_config config;
    t_lookahead_ctx ctx;
    t_search_scope scope;
    t_sol_info result;
    t_node_state before;
    t_node_order *cache;

    reset(&config);
    /* Lookahead is same-node traversal, not DFS at the parent's bound. */
    puzzle.run.cur_node->search_policy.limits.max_depth = 0;
    prepare(&ctx, &scope);
    before = *puzzle.run.cur_node;
    cache = puzzle.run.cur_node->order_cache;
    cache->state.refresh_entropy[ORDER_COMPACT] = puzzle.run.cur_node->domain.remaining_entropy + 1000000;
    result = run_tree_search(&puzzle, &config, LOOKAHEAD_POS);
    assert(!result.exhausted && result.solutions_registered == 0);
    /* Positive probes are line probes here; negative ones visit a node. */
    assert(puzzle.run.lookahead_probes_count == (t_node_count)cache->items.count);
    assert(puzzle.run.nodes_visited == 0);
    result = run_tree_search(&puzzle, &config, LOOKAHEAD_NEG);
    assert(!result.exhausted && result.solutions_registered == 0);
    assert(puzzle.run.lookahead_probes_count == (t_node_count)(2 * cache->items.count));
    assert(puzzle.run.nodes_visited == (t_node_count)cache->items.count);
    assert(puzzle.run.main_nodes_visited == 0 && puzzle.run.solutions_found == 0);
    assert(cache->state.refresh_entropy[ORDER_COMPACT] == before.domain.remaining_entropy + 1000000);
    assert(memcmp(&before.domain, &puzzle.run.cur_node->domain, sizeof(before.domain)) == 0);
    /* No scheduled value: nothing is probed. */
    ctx.values = 0;
    result = run_tree_search(&puzzle, &config, LOOKAHEAD_POS);
    assert(!result.exhausted && result.solutions_registered == 0);
    assert(puzzle.run.lookahead_probes_count == (t_node_count)(2 * cache->items.count));
    leave_lookahead(puzzle.run.cur_node, &scope);
    assert(puzzle.run.cur_node->search_policy.mode == SEARCH_DFS);
    assert(puzzle.run.cur_node->lookahead_ctx == NULL);
    assert(puzzle.run.cur_node->search_policy.limits.max_depth == 0);
    free_solution_storage(&puzzle);
}

static void test_same_node_terminal_outcomes(void)
{
    t_lookahead_config config;
    t_lookahead_ctx ctx;
    t_search_scope scope;
    t_sol_info result;

    reset(&config);
    prepare(&ctx, &scope);
    puzzle.run.cur_node->domain.is_complete = 1;
    result = run_tree_search(&puzzle, &config, LOOKAHEAD_POS);
    assert(!result.exhausted && result.solutions_registered == 0);
    assert(puzzle.run.nodes_visited == 0 && puzzle.run.solutions_found == 0);
    puzzle.run.cur_node->domain.is_invalid = 1;
    result = run_tree_search(&puzzle, &config, LOOKAHEAD_NEG);
    assert(result.exhausted && result.solutions_registered == 0);
    assert(puzzle.run.nodes_visited == 0 && puzzle.run.solutions_found == 0);
    leave_lookahead(puzzle.run.cur_node, &scope);
    free_solution_storage(&puzzle);
}

int main(void)
{
    test_frame_cursor_progress();
    test_complete_passes();
    test_same_node_terminal_outcomes();
    return (0);
}
