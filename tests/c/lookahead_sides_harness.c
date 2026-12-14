/* Lookahead sides and frozen value sets: which assignments get probed. */
#include <assert.h>
#include <string.h>
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "prune_lookahead.h"
#include "lookahead_dive.h"
#include "grid_interface.h"
#include "solution_storage.h"

static t_solver_state puzzle;

/* Values 2 and 4 of the 4x4 grid. */
#define SOME_VALUES ((1u << 1) | (1u << 3))
#define ALL_VALUES 0xfu

/* Probes per (cell, value) and side: [side][cell][value - 1]. */
static int probes[2][16][4];

t_probe_result __real_probe_assumption(t_solver_state *, t_node_transition,
                                      int, t_check_mode);
t_probe_result __real_probe_exclusion(t_solver_state *, t_node_transition,
                                     int, t_check_mode);

t_probe_result __wrap_probe_assumption(t_solver_state *solver,
    t_node_transition next, int depth, t_check_mode mode)
{
    if (solver->run.cur_node->tree.lookahead_depth == 0)
        probes[0][next.cell_idx][next.cell_val - 1]++;
    return __real_probe_assumption(solver, next, depth, mode);
}

t_probe_result __wrap_probe_exclusion(t_solver_state *solver,
    t_node_transition next, int depth, t_check_mode mode)
{
    if (solver->run.cur_node->tree.lookahead_depth == 0)
        probes[1][next.cell_idx][next.cell_val - 1]++;
    return __real_probe_exclusion(solver, next, depth, mode);
}

/* On the empty grid every cell of a scheduled value is probed once on each
 * enabled side, and nothing else is. */
static void check_probes(t_lookahead_pass side, unsigned int values)
{
    int cell, value, expected;

    for (cell = 0; cell < 16; cell++)
        for (value = 0; value < 4; value++)
        {
            expected = (values >> value) & 1u;
            assert(probes[0][cell][value] == (expected && side != LOOKAHEAD_NEG));
            assert(probes[1][cell][value] == (expected && side != LOOKAHEAD_POS));
        }
}

static void check_side(t_lookahead_pass side, unsigned int values)
{
    t_lookahead_config config;

    memset(&puzzle, 0, sizeof(puzzle));
    init_puzzle(&puzzle, 4, 1);
    memset(&config, 0, sizeof(config));
    config.depth.positive = 1;
    config.depth.negative = 1;
    config.passes = side;
    config.check_mode = g_check_constr;
    memset(probes, 0, sizeof(probes));
    run_lookahead(&puzzle, &config, values);
    assert(!puzzle.run.cur_node->domain.is_invalid);
    assert(puzzle.run.cur_node->lookahead_ctx == NULL);
    assert(puzzle.run.cur_node->order_cache->items.count == 64);
    check_probes(side, values);
    /* Each separate invocation must also start a fresh traversal. */
    memset(probes, 0, sizeof(probes));
    run_lookahead(&puzzle, &config, values);
    check_probes(side, values);
    free_solution_storage(&puzzle);
}

int main(void)
{
    t_lookahead_pass sides[] = {
        LOOKAHEAD_POS, LOOKAHEAD_NEG, LOOKAHEAD_BOTH};
    unsigned int values[] = {SOME_VALUES, ALL_VALUES};
    int i, j;

    for (i = 0; i < 3; i++)
        for (j = 0; j < 2; j++)
            check_side(sides[i], values[j]);
    return (0);
}
