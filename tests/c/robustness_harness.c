#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "puzzle_solver.h"
#include "search_timeout.h"
#include "prune_check_constr.h"
#include "node_selection_score.h"
#include "node_selection_transition.h"
#include "solution_storage.h"
#include "params_config.h"
#include "params_table.h"
#include <assert.h>
#include <limits.h>
#include <math.h>
#include <stddef.h>
#include <string.h>

static t_solver_state g_puzzle;

static void test_exact_width_types(void)
{
    assert(sizeof(t_u16) * CHAR_BIT == 16);
    assert(sizeof(t_u64) * CHAR_BIT == 64);
    assert(sizeof(t_sol_count) * CHAR_BIT == 64);
    assert(sizeof(t_node_count) * CHAR_BIT == 64);
}

/* Boundary lines: a height with no position or impossible clues leave no
 * permutation; a line without clues is left unpruned. Inputs and outputs
 * are per-height position sets. */
static void test_line_support_boundaries(void)
{
    static t_line_support ls;
    static t_work_state work;
    t_u16 no_position[1] = {0};
    t_u16 full[3] = {7, 7, 7};
    t_u16 one[1] = {1};
    int clue1[2] = {1, 0};
    int none[2] = {0, 0};
    int contradictory[2] = {3, 3};
    int too_large[2] = {4, 0};

    ls.work = &work;
    assert(!line_support_solve(&ls, no_position, 1, clue1));
    assert(line_support_solve(&ls, one, 1, clue1));
    assert(ls.supp[1] == 1);
    assert(line_support_solve(&ls, full, 3, none));
    assert(ls.supp[1] == 7 && ls.supp[3] == 7);
    assert(!line_support_solve(&ls, full, 3, contradictory));
    assert(!line_support_solve(&ls, full, 3, too_large));
}

static void test_one_cell_scores(void)
{
    t_node_transition tr;
    t_node_order *cache;

    assert(init_puzzle(&g_puzzle, 1, 1));
    init_node_transition(&tr);
    tr.cell_idx = 0;
    tr.cell_val = 1;
    score_transition_strat(g_puzzle.run.cur_node, &tr);
    assert(isfinite(tr.score));
    cache = g_puzzle.run.cur_node->order_cache;
    cache->items.meta[0].drop_pos = -1;
    cache->items.meta[0].drop_neg = -1;
    cache->items.meta[0].cached_br_score = tr.score;
    cache->state.lookahead_build_entropy = 0;
    assert(isfinite(calculate_blended_score(g_puzzle.run.cur_node, cache, 0)));
    free_solution_storage(&g_puzzle);
}

static void test_storage_overflow(void)
{
    assert(!init_solution_storage(&g_puzzle, MAX_SOL_COUNT));
    assert(g_puzzle.run.solutions == NULL);
    assert(init_solution_storage(&g_puzzle, 0));
    assert(g_puzzle.run.solutions == &g_puzzle.run.sol_node_storage);
}

static int all_zero(const void *data, size_t bytes)
{
    const unsigned char *b = data;

    for (size_t i = 0; i < bytes; ++i)
        if (b[i])
            return 0;
    return 1;
}

/* Each lifetime group is reset by its own rule, whatever the layout. */
static void test_reset_by_lifetime(void)
{
    memset(&g_puzzle.run, 0x5a, sizeof(g_puzzle.run));
    memset(&g_puzzle.line_support, 0x5a, sizeof(g_puzzle.line_support));
    memset(&g_puzzle.timeout, 0x5a, sizeof(g_puzzle.timeout));
    g_puzzle.order_stack.top_idx = 7;
    g_puzzle.order_stack.built_top = 5;
    g_puzzle.order_stack.orders[3].items.count = 42;
    g_puzzle.work_model.set = 1;
    g_puzzle.config.ready = 1;
    search_stop_init(&g_puzzle.stop);
    search_request_stop(&g_puzzle.stop);
    reset_instance_state(&g_puzzle);
    assert(g_puzzle.work_model.set && g_puzzle.config.ready);
    g_puzzle.work_model.set = 0;
    g_puzzle.config.ready = 0;
    assert(all_zero(&g_puzzle.run, sizeof(g_puzzle.run)));
    assert(all_zero(&g_puzzle.line_support, sizeof(g_puzzle.line_support)));
    assert(all_zero(&g_puzzle.timeout, sizeof(g_puzzle.timeout)));
    assert(g_puzzle.order_stack.top_idx == 0);
    assert(g_puzzle.order_stack.built_top == 0);
    assert(g_puzzle.order_stack.orders[3].items.count == 42);
    assert(search_stop_requested(&g_puzzle.stop));
    search_clear_stop(&g_puzzle.stop);
    g_puzzle.order_stack.orders[3].items.count = 0;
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

    assert(bind_solution_storage(&g_puzzle, 1, &g_puzzle.run.sol_node_storage,
                                 sizeof(g_puzzle.run.sol_node_storage)));
    assert(init_puzzle_bound(&g_puzzle, 4));
    assert(solve_puzzle(&g_puzzle, -1) == 0);
    assert(search_timeout_stopped(&g_puzzle.timeout));

    reset_instance_state(&g_puzzle);
    search_clear_stop(&g_puzzle.stop);
    assert(bind_solution_storage(&g_puzzle, 1, &g_puzzle.run.sol_node_storage,
                                 sizeof(g_puzzle.run.sol_node_storage)));
    assert(init_puzzle_bound(&g_puzzle, 4));
    assert(solve_puzzle(&g_puzzle, -1) == 1);
    assert(!search_timeout_stopped(&g_puzzle.timeout));

    /* The budget belongs to the instance and a reset disables it. */
    const t_search_budget budget = {1, 0, 0};
    search_timeout_set_budget(&g_puzzle.timeout, &budget);
    assert(g_puzzle.timeout.active);
    free_solution_storage(&g_puzzle);
    reset_instance_state(&g_puzzle);
    assert(!g_puzzle.timeout.active && !g_puzzle.timeout.budget.main_nodes);
}

/* Member-wise, so the struct's padding bytes do not matter. */
static int params_equal(const t_solver_params *a, const t_solver_params *b)
{
    for (size_t i = 0; i < PARAM_COUNT; ++i)
    {
        size_t width = param_table[i].integer ? sizeof(int) : sizeof(double);

        if (memcmp((const char *)a + param_table[i].offset,
                   (const char *)b + param_table[i].offset, width))
            return 0;
    }
    return 1;
}

/* Every instance owns its parameters (config.params). A build without
 * SKY_MUTABLE_PARAMETERS has no setter, so that copy always equals the
 * compiled defaults, and solver_params returns the constant object itself,
 * which lets LTO fold the values. */
static void test_parameter_source(void)
{
    static t_solver_state fresh;

    assert(!fresh.config.ready);
    solver_config_ensure(&fresh.config);
    assert(fresh.config.ready);
    assert(params_equal(&fresh.config.params, solver_params_default()));
#ifdef SKY_MUTABLE_PARAMETERS
    assert(solver_params(&fresh) == &fresh.config.params);
#else
    assert(solver_params(&fresh) == solver_params_default());
    /* After the solves and resets above, the copy still holds them. */
    assert(g_puzzle.config.ready);
    assert(params_equal(&g_puzzle.config.params, solver_params_default()));
#endif
}

int main(void)
{
    test_exact_width_types();
    test_line_support_boundaries();
    test_one_cell_scores();
    test_storage_overflow();
    test_reset_by_lifetime();
    test_solver_owned_stop();
    test_parameter_source();
    return (0);
}
