/* The branching choice against its definition (node_selection.h): the line with
 * the best score, its highest digit that is not placed, and the cell with the
 * fewest digits, ties going to the best crossing line and the lowest place.
 * Lines whose clues are settled only count when no others have open cells. */
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "candidates.h"
#include "root_domain.h"
#include "node_selection.h"
#include "bit_ops.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>

static void remove_candidates(t_solver_state *puzzle, int cell, int digits)
{
    const t_cell *at = &puzzle->tables.cells[cell];
    int digit;

    for (digit = 0; digits >> digit; digit++)
        if (digits >> digit & 1)
            remove_places(puzzle, at->lines[0], digit, 1 << at->places[0]);
}

static t_solver_state g_puzzle;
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
    return SCORE_UNIT * g_puzzle.run.cur_node->open_cells[line]
        + g_puzzle.run.line_scores[line];
}

static int count_open(int line)
{
    const t_node_state *node = g_puzzle.run.cur_node;
    int i, cell, count = 0;

    for (i = 0; i < g_puzzle.run.size; i++)
    {
        cell = g_puzzle.tables.line_cells[line][i];
        count += !(node->cells[cell] & PLACED);
    }
    return count;
}

static void check(int size)
{
    const t_node_state *node = g_puzzle.run.cur_node;
    int line, chosen = -1, digit, i, best = -1, best_cross = 0;
    int cell, cross, count, fewest = 0, any_open = 0;
    t_choice choice;

    for (line = 0; line < 2 * size; line++)
    {
        assert(node->open_cells[line] == count_open(line));
        assert((node->unfilled_lines >> line & 1) == (count_open(line) > 0));
        any_open |= count_open(line) && node->open_lines >> line & 1;
    }
    for (line = 0; line < 2 * size; line++)
        if (count_open(line) && (!any_open || node->open_lines >> line & 1)
            && (chosen < 0 || line_score(line) > line_score(chosen)))
            chosen = line;
    digit = size - 1;
    while (bit_count(node->places[chosen][digit]) <= 1)
        digit--;
    for (i = 0; i < size; i++)
    {
        cell = g_puzzle.tables.line_cells[chosen][i];
        cross = chosen < size ? size + i : i;
        if (!(node->places[chosen][digit] >> i & 1))
            continue;
        count = bit_count(node->cells[cell]);
        if (best >= 0 && (count > fewest || (count == fewest
                    && line_score(cross) <= line_score(best_cross))))
            continue;
        fewest = count;
        best_cross = cross;
        best = cell;
    }
    choice = select_choice(&g_puzzle);
    if (choice.cell != best || choice.digit != digit)
    {
        fprintf(stderr, "size %d: chose cell %d digit %d, expected %d %d\n",
            size, choice.cell, choice.digit, best, digit);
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
            /* The largest clue weight the registry allows, and none. */
            if (run % 3 < 2)
                g_puzzle.tables.clue_weight = run % 3 * SCORE_UNIT;
            for (line = 0; line < 2 * size; line++)
                for (cell = 0; cell < 2; cell++)
                    g_puzzle.run.clues[line][cell]
                        = next_rand(2) ? 0 : next_rand(size) + 1;
            g_puzzle.config.prepared_size = 0;
            init_root_domain(&g_puzzle);
            for (line = 0; line < 2 * size; line++)
            {
                assert(g_puzzle.run.line_scores[line]
                    == g_puzzle.tables.clue_weight * (2 * MAX_SIZE
                        - g_puzzle.run.clues[line][0]
                        - g_puzzle.run.clues[line][1]));
                if (next_rand(3) == 0)
                    g_puzzle.run.line_scores[line] += next_rand(2)
                        ? LINE_SCORE_LIMIT / 2 : next_rand(100000);
            }
            if (g_puzzle.run.is_invalid || !place_singles(&g_puzzle)
                || !g_puzzle.run.cur_node->unfilled_lines)
            {
                free_solution_storage(&g_puzzle);
                continue;
            }
            check(size);
            while (g_puzzle.run.cur_node->unfilled_lines)
            {
                cell = next_rand(size * size);
                digit = next_rand(size);
                if (!(g_puzzle.run.cur_node->cells[cell] >> digit & 1))
                    continue;
                remove_candidates(&g_puzzle, cell, 1 << digit);
                if (!place_singles(&g_puzzle))
                    break;
                g_puzzle.run.cur_node->open_lines &= ~(1u << next_rand(2 * size));
                if (g_puzzle.run.cur_node->unfilled_lines)
                    check(size);
            }
            free_solution_storage(&g_puzzle);
        }
    return 0;
}
