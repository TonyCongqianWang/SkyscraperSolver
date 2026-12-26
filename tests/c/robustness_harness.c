#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "puzzle_solver.h"
#include "search_timeout.h"
#include "solution_growth.h"
#include "solution_storage.h"
#include "params_config.h"
#include "params_table.h"
#include <assert.h>
#include <limits.h>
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

static void *unwanted_resize(void *block, size_t bytes)
{
    (void)block;
    (void)bytes;
    assert(0);
    return NULL;
}

static void test_storage_overflow(void)
{
    /* The largest limit starts with little storage. */
    assert(init_solution_storage(&g_puzzle, MAX_SOL_COUNT));
    assert(g_puzzle.run.storage_capacity < 10000);
    free_solution_storage(&g_puzzle);
    assert(g_puzzle.run.solutions == NULL);
    /* A size that overflows is never asked for. */
    assert(solution_storage_size(MAX_SOL_COUNT) == 0);
    g_puzzle.run.storage_capacity = MAX_SOL_COUNT / sizeof(t_solution);
    allow_solution_growth(&g_puzzle, MAX_SOL_COUNT, unwanted_resize);
    assert(!grow_solution_storage(&g_puzzle));
    assert(g_puzzle.run.is_out_of_memory);
    assert(init_solution_storage(&g_puzzle, 0));
    assert(g_puzzle.run.solutions == &g_puzzle.run.single_solution);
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
    memset(&g_puzzle.timeout, 0x5a, sizeof(g_puzzle.timeout));
    g_puzzle.work_model.set = 1;
    g_puzzle.config.ready = 1;
    search_stop_init(&g_puzzle.stop);
    search_request_stop(&g_puzzle.stop);
    reset_instance_state(&g_puzzle);
    assert(g_puzzle.work_model.set && g_puzzle.config.ready);
    g_puzzle.work_model.set = 0;
    g_puzzle.config.ready = 0;
    assert(all_zero(&g_puzzle.run, offsetof(t_puzzle_run, single_solution)));
    assert(all_zero(&g_puzzle.timeout, sizeof(g_puzzle.timeout)));
    assert(search_stop_requested(&g_puzzle.stop));
    search_clear_stop(&g_puzzle.stop);
}

/* An instance that held other data, or another size, solves correctly. */
static void test_dirty_instance(void)
{
    memset(&g_puzzle.tables, 0x5a, sizeof(g_puzzle.tables));
    for (int size = MAX_SIZE; size > 0; --size)
    {
        memset(&g_puzzle.run, 0x5a, sizeof(g_puzzle.run));
        assert(init_puzzle(&g_puzzle, size, 1));
        solve_puzzle(&g_puzzle);
        assert(g_puzzle.run.solutions_found == 1);
        free_solution_storage(&g_puzzle);
    }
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

    assert(bind_solution_storage(&g_puzzle, 1, &g_puzzle.run.single_solution,
                                 sizeof(g_puzzle.run.single_solution)));
    assert(init_puzzle_bound(&g_puzzle, 4));
    solve_puzzle(&g_puzzle);
    assert(g_puzzle.run.solutions_found == 0);
    assert(search_timeout_stopped(&g_puzzle.timeout));

    reset_instance_state(&g_puzzle);
    search_clear_stop(&g_puzzle.stop);
    assert(bind_solution_storage(&g_puzzle, 1, &g_puzzle.run.single_solution,
                                 sizeof(g_puzzle.run.single_solution)));
    assert(init_puzzle_bound(&g_puzzle, 4));
    solve_puzzle(&g_puzzle);
    assert(g_puzzle.run.solutions_found == 1);
    assert(!search_timeout_stopped(&g_puzzle.timeout));

    /* The budget belongs to the instance and a reset disables it. */
    const t_search_budget budget = {1, 0};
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
    test_storage_overflow();
    test_reset_by_lifetime();
    test_dirty_instance();
    test_solver_owned_stop();
    test_parameter_source();
    return (0);
}
