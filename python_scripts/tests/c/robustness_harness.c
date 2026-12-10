#include "puzzle_init.h"
#include "puzzle_solver.h"
#include "search_timeout.h"
#include "prune_check_constr.h"
#include "node_selection_score.h"
#include "node_selection_transition.h"
#include "solution_storage.h"
#include <assert.h>
#include <limits.h>
#include <math.h>
#include <stddef.h>

static t_solver_state g_puzzle;

static void test_exact_width_types(void)
{
    assert(sizeof(t_u16) * CHAR_BIT == 16);
    assert(sizeof(t_u64) * CHAR_BIT == 64);
    assert(sizeof(t_sol_count) * CHAR_BIT == 64);
    assert(sizeof(t_node_count) * CHAR_BIT == 64);
    assert(sizeof(t_dp_mask) * CHAR_BIT >= MAX_SIZE + 1);
}

static void test_dp_unreachable_masks(void)
{
    t_dp_tables dp;
    int empty_domain[1] = {0};

    /* Only boundary rows are initialised; fills write the empty count set
     * for every unreachable state in the other rows. */
    init_dp_tables(&dp, 1);
    assert(dp.pref[0][0] == 1);
    assert(dp.pref[0][1] == 0);
    assert(dp.suff[1][1] == 1);
    fill_pref_dp(&dp, empty_domain, 1);
    fill_suff_dp(&dp, empty_domain, 1);
    assert(dp.pref[1][1] == 0);
    assert(dp.suff[0][1] == 0);
    assert(dp.pref[1][0] == 0);
    assert(dp.suff[0][0] == 0);
}

static void test_one_cell_scores(void)
{
    t_node_transition tr;
    t_node_order *cache;

    assert(init_puzzle(&g_puzzle, 1, 1));
    init_node_transition(&tr);
    tr.cell_idx = 0;
    tr.cell_val = 1;
    score_transition_strat(g_puzzle.cur_node, &tr);
    assert(isfinite(tr.score));
    cache = g_puzzle.cur_node->order_cache;
    cache->items.meta[0].drop_pos = -1;
    cache->items.meta[0].drop_neg = -1;
    cache->items.meta[0].cached_br_score = tr.score;
    cache->state.lookahead_build_entropy = 0;
    assert(isfinite(calculate_blended_score(g_puzzle.cur_node, cache, 0)));
    free_solution_storage(&g_puzzle);
}

static void test_storage_overflow(void)
{
    assert(!init_solution_storage(&g_puzzle, MAX_SOL_COUNT));
    assert(g_puzzle.solutions == NULL);
    assert(init_solution_storage(&g_puzzle, 0));
    assert(g_puzzle.solutions == &g_puzzle.sol_node_storage);
}

/* reset_instance_state clears every byte before stop, so any member added
 * after it would silently survive between puzzles. */
static void test_stop_is_last_member(void)
{
    assert(sizeof(t_solver_state) - offsetof(t_solver_state, stop)
           - sizeof(t_search_stop) < _Alignof(t_solver_state));
}

static void test_solver_owned_stop(void)
{
    t_search_stop other_stop;

    assert(init_puzzle(&g_puzzle, 4, 1));
    search_stop_init(&other_stop);
    search_request_stop(&g_puzzle.stop);
    reset_instance_state(&g_puzzle);
    assert(search_stop_requested(&g_puzzle.stop));
    assert(!search_stop_requested(&other_stop));

    assert(bind_solution_storage(&g_puzzle, 1, &g_puzzle.sol_node_storage,
                                 sizeof(g_puzzle.sol_node_storage)));
    assert(init_puzzle_bound(&g_puzzle, 4));
    assert(solve_puzzle(&g_puzzle, -1) == 0);
    assert(search_timeout_stopped());

    reset_instance_state(&g_puzzle);
    search_clear_stop(&g_puzzle.stop);
    assert(bind_solution_storage(&g_puzzle, 1, &g_puzzle.sol_node_storage,
                                 sizeof(g_puzzle.sol_node_storage)));
    assert(init_puzzle_bound(&g_puzzle, 4));
    assert(solve_puzzle(&g_puzzle, -1) == 1);
    assert(!search_timeout_stopped());
    free_solution_storage(&g_puzzle);
}

int main(void)
{
    test_exact_width_types();
    test_dp_unreachable_masks();
    test_one_cell_scores();
    test_storage_overflow();
    test_stop_is_last_member();
    test_solver_owned_stop();
    return (0);
}
