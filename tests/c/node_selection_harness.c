/* The branching choice against its definition (node_selection.h): the best
 * score over every candidate of a cell that is not placed, ties going to the
 * lowest cell and then to the highest digit. The solver computes the scores
 * in 16 bits, a row at a time. */
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "candidates.h"
#include "root_domain.h"
#include "node_selection.h"
#include "size_tables.h"
#include "bit_ops.h"
#include <stdio.h>
#include <stdlib.h>

static t_solver_state g_puzzle;
static unsigned int g_rng = 2463534242u;

static int next_rand(int limit)
{
    g_rng ^= g_rng << 13;
    g_rng ^= g_rng >> 17;
    g_rng ^= g_rng << 5;
    return (int)(g_rng % (unsigned int)limit);
}

static int line_score(int line, int digit)
{
    const t_u16 *places = g_puzzle.run.cur_node->places[line];
    int count, candidates = 0, i;

    for (i = 0; i < g_puzzle.run.size; i++)
        candidates += bit_count(places[i]);
    count = bit_count(places[digit]);
    return g_puzzle.tables.candidate_weight * candidates
        + g_puzzle.tables.failure_weight * g_puzzle.run.failures[line]
        - SCORE_UNIT * count * count;
}

static void check(int size)
{
    const t_node_state *node = g_puzzle.run.cur_node;
    int cell, digit, score, best = 0, best_cell = -1, best_digit = 0;
    t_choice choice;

    for (cell = 0; cell < size * size; cell++)
        for (digit = size - 1; digit >= 0; digit--)
        {
            if (node->fixed[cell / 64] >> (cell % 64) & 1
                || !(node->cells[cell] >> digit & 1))
                continue;
            score = line_score(cell % size, digit)
                + line_score(size + cell / size, digit);
            if (best_cell >= 0 && score <= best)
                continue;
            best = score;
            best_cell = cell;
            best_digit = digit;
        }
    choice = select_choice(&g_puzzle);
    if (choice.cell != best_cell || choice.digit != best_digit)
    {
        fprintf(stderr, "size %d: chose cell %d digit %d, expected %d %d\n",
            size, choice.cell, choice.digit, best_cell, best_digit);
        exit(1);
    }
}

int main(void)
{
    int size, run, line, cell, digit;

    for (size = 2; size <= MAX_SIZE; size++)
        for (run = 0; run < 120; run++)
        {
            if (!init_puzzle(&g_puzzle, size, 1))
                return 2;
            /* The largest weights the registry allows, and none. */
            if (run % 3 < 2)
                g_puzzle.tables.candidate_weight = run % 3 * 2 * SCORE_UNIT;
            if (run % 4 < 2)
                g_puzzle.tables.failure_weight = run % 4 * 3 * SCORE_UNIT / 2;
            g_puzzle.tables.failure_limit
                = find_failure_limit(&g_puzzle.tables, size);
            g_puzzle.config.prepared_size = 0;
            init_root_domain(&g_puzzle);
            for (line = 0; line < 2 * size; line++)
                g_puzzle.run.failures[line] = next_rand(3)
                    ? 0 : (next_rand(2) ? g_puzzle.tables.failure_limit
                        : next_rand(g_puzzle.tables.failure_limit + 1));
            check(size);
            while (g_puzzle.run.cur_node->num_unset)
            {
                cell = next_rand(size * size);
                digit = next_rand(size);
                if (!(g_puzzle.run.cur_node->cells[cell] >> digit & 1))
                    continue;
                remove_digits(&g_puzzle, cell, 1 << digit);
                if (!place_singles(&g_puzzle))
                    break;
                if (g_puzzle.run.cur_node->num_unset)
                    check(size);
            }
            free_solution_storage(&g_puzzle);
        }
    return 0;
}
