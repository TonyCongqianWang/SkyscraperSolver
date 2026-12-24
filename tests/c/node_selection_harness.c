/* The branching choice against its definition (node_selection.h): the line with
 * the best score, its digit with the fewest places, and the place with the best
 * crossing line, ties going to the lowest line, highest digit, lowest place. */
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "candidates.h"
#include "root_domain.h"
#include "node_selection.h"
#include "bit_ops.h"
#include <assert.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>

static t_solver_state g_puzzle;
static int g_score;
static unsigned int g_rng = 2463534242u;

static int next_rand(int limit)
{
    g_rng ^= g_rng << 13;
    g_rng ^= g_rng >> 17;
    g_rng ^= g_rng << 5;
    return (int)(g_rng % (unsigned int)limit);
}

static int line_score(int line)
{
    return g_puzzle.tables.open_weight * g_puzzle.run.cur_node->open_cells[line]
        + g_puzzle.tables.failure_weight * g_puzzle.run.failures[line];
}

static int count_open(int line)
{
    const t_node_state *node = g_puzzle.run.cur_node;
    int i, cell, count = 0;

    for (i = 0; i < g_puzzle.run.size; i++)
    {
        cell = g_puzzle.tables.line_cells[line][i];
        count += !(node->fixed[cell / 64] >> (cell % 64) & 1);
    }
    return count;
}

static void check(int size)
{
    const t_node_state *node = g_puzzle.run.cur_node;
    int line, chosen = -1, digit, best_digit = -1, i, best = -1, cross, score;
    int count;
    t_choice choice;

    for (line = 0; line < 2 * size; line++)
    {
        assert(node->open_cells[line] == count_open(line));
        if (count_open(line)
            && (chosen < 0 || line_score(line) > line_score(chosen)))
            chosen = line;
    }
    for (digit = size - 1; digit >= 0; digit--)
        if (bit_count(node->places[chosen][digit]) > 1
            && (best_digit < 0 || bit_count(node->places[chosen][digit])
                < bit_count(node->places[chosen][best_digit])))
            best_digit = digit;
    for (i = 0; i < size; i++)
    {
        if (!(node->places[chosen][best_digit] >> i & 1))
            continue;
        cross = chosen < size ? size + i : i;
        count = bit_count(node->places[cross][best_digit]);
        score = line_score(cross) - SCORE_UNIT * count * count;
        if (best >= 0 && score <= g_score)
            continue;
        g_score = score;
        best = g_puzzle.tables.line_cells[chosen][i];
    }
    choice = select_choice(&g_puzzle);
    if (choice.cell != best || choice.digit != best_digit)
    {
        fprintf(stderr, "size %d: chose cell %d digit %d, expected %d %d\n",
            size, choice.cell, choice.digit, best, best_digit);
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
                g_puzzle.tables.open_weight = run % 3 * 40 * SCORE_UNIT;
            if (run % 4 < 2)
                g_puzzle.tables.failure_weight = run % 4 * 10 * SCORE_UNIT;
            g_puzzle.config.prepared_size = 0;
            init_root_domain(&g_puzzle);
            for (line = 0; line < 2 * size; line++)
                g_puzzle.run.failures[line] = next_rand(3)
                    ? 0 : (next_rand(2) ? USHRT_MAX : next_rand(100));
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
