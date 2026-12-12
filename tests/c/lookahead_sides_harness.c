/* Lookahead sides, frozen line sets and D1-only, depth-1 score recording. */
#include <assert.h>
#include <string.h>
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "prune_lookahead.h"
#include "grid_interface.h"
#include "solution_storage.h"

static t_solver_state puzzle;

/* Column 1 and row 2 of the 4x4 grid. */
#define SOME_LINES ((1u << 1) | (1u << (4 + 2)))
#define ALL_LINES 0xffu

static int is_scheduled(int cell, unsigned int lines)
{
    return ((lines >> (cell % 4)) & 1u) || ((lines >> (4 + cell / 4)) & 1u);
}

static void check_observations(t_lookahead_pass side, unsigned int lines,
                               int records)
{
    t_node_order *cache;
    int i, probed;

    cache = puzzle.run.cur_node->order_cache;
    for (i = 0; i < cache->items.count; i++)
    {
        probed = records && is_scheduled(cache->items.entries[i].cell_idx,
                                         lines);
        if (probed && side != LOOKAHEAD_NEG)
            assert(cache->items.meta[i].drop_pos >= 0);
        else
            assert(cache->items.meta[i].drop_pos == -1);
        if (probed && side != LOOKAHEAD_POS)
            assert(cache->items.meta[i].drop_neg >= 0);
        else
            assert(cache->items.meta[i].drop_neg == -1);
    }
}

static void check_side(t_lookahead_pass side, unsigned int lines, int records)
{
    t_lookahead_config config;
    t_node_order *cache;
    int i;

    memset(&puzzle, 0, sizeof(puzzle));
    init_puzzle(&puzzle, 4, 1);
    memset(&config, 0, sizeof(config));
    config.depth.positive = 1;
    config.depth.negative = 1;
    config.passes = side;
    config.check_mode = g_check_constr;
    run_lookahead(&puzzle, &config, lines, records);
    assert(!puzzle.run.cur_node->domain.is_invalid);
    assert(puzzle.run.cur_node->lookahead_ctx == NULL);
    cache = puzzle.run.cur_node->order_cache;
    assert(cache->items.count == 64);
    if (side == LOOKAHEAD_BOTH && records)
    {
        assert(cache->state.lookahead_build_entropy
            == puzzle.run.cur_node->domain.remaining_entropy);
        assert(cache->state.scores_dirty == 1);
    }
    else
    {
        assert(cache->state.lookahead_build_entropy == -1);
        assert(cache->state.scores_dirty == 0);
    }
    check_observations(side, lines, records);
    /* Each separate invocation must also start a fresh traversal. */
    for (i = 0; i < cache->items.count; i++)
    {
        cache->items.meta[i].drop_pos = -1;
        cache->items.meta[i].drop_neg = -1;
    }
    run_lookahead(&puzzle, &config, lines, records);
    check_observations(side, lines, records);
    free_solution_storage(&puzzle);
}

/* A deeper probe still prunes but records no observation for its side. */
static void check_deep_side_not_recorded(void)
{
    t_lookahead_config config;
    t_node_order *cache;
    int i;

    memset(&puzzle, 0, sizeof(puzzle));
    init_puzzle(&puzzle, 4, 1);
    memset(&config, 0, sizeof(config));
    config.depth.positive = 2;
    config.depth.negative = 1;
    config.passes = LOOKAHEAD_BOTH;
    config.check_mode = g_check_constr;
    run_lookahead(&puzzle, &config, ALL_LINES, 1);
    cache = puzzle.run.cur_node->order_cache;
    for (i = 0; i < cache->items.count; i++)
    {
        assert(cache->items.meta[i].drop_pos == -1);
        assert(cache->items.meta[i].drop_neg >= 0);
    }
    free_solution_storage(&puzzle);
}

int main(void)
{
    t_lookahead_pass sides[] = {
        LOOKAHEAD_POS, LOOKAHEAD_NEG, LOOKAHEAD_BOTH};
    unsigned int lines[] = {SOME_LINES, ALL_LINES};
    int i, j, records;

    for (i = 0; i < 3; i++)
        for (j = 0; j < 2; j++)
            for (records = 0; records <= 1; records++)
                check_side(sides[i], lines[j], records);
    check_deep_side_not_recorded();
    return (0);
}
