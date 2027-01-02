/* The branching choice against its definition (node_selection.h): the line with
 * the best score, its highest digit that is not placed, and the cell with the
 * fewest digits, ties going to the best crossing line and the lowest place.
 * Lines whose clues are settled only count when no others have open cells.
 * After many dead ends the line and the digit follow the rule for hard puzzles. */
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "candidates.h"
#include "candidate_access.h"
#include "root_domain.h"
#include "node_selection.h"
#include "bit_ops.h"
#include <assert.h>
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

static int line_cell(int line, int place)
{
    int size = g_puzzle.run.size;

    return line < size ? place * size + line : (line - size) * size + place;
}

static int line_score(int line)
{
    return SCORE_UNIT * g_puzzle.run.cur_node->open_cells[line]
        + g_puzzle.run.line_scores[line];
}

static int count_open(int line)
{
    int i, cell, count = 0;

    for (i = 0; i < g_puzzle.run.size; i++)
    {
        cell = line_cell(line, i);
        count += is_unplaced(&g_puzzle, DIGIT,
            candidate_of(g_puzzle.run.size, cell, 0));
    }
    return count;
}

static int count_places(int line, int digit)
{
    int i, count = 0;

    for (i = 0; i < g_puzzle.run.size; i++)
        count += has_candidate(&g_puzzle, DIGIT, candidate_of(g_puzzle.run.size,
                line_cell(line, i), digit));
    return count;
}

/* The cells of the line in which the digit is still a candidate to decide. */
static int count_unplaced(int line, int digit)
{
    int i, count = 0;
    t_candidate candidate;

    for (i = 0; i < g_puzzle.run.size; i++)
    {
        candidate = candidate_of(g_puzzle.run.size, line_cell(line, i), digit);
        count += has_candidate(&g_puzzle, DIGIT, candidate)
            && is_unplaced(&g_puzzle, DIGIT, candidate);
    }
    return count;
}

static int is_open(const t_node_state *node, int line)
{
    return (node->open_clues >> line | node->open_clues >> (line + CLUE_SHIFT)) & 1;
}

/* The cell for the digit in the chosen line, against the one of the solver. */
static void check_place(int size, int chosen, int digit)
{
    const t_node_state *node = g_puzzle.run.cur_node;
    int i, best = -1, best_cross = 0, cell, cross, cost, least = 0, steps;
    t_candidate choice;

    for (i = 0; i < size; i++)
    {
        cell = line_cell(chosen, i);
        cross = chosen < size ? size + i : i;
        if (!has_candidate(&g_puzzle, DIGIT, candidate_of(size, cell, digit)))
            continue;
        cost = SCORE_UNIT * bit_count(cell_digits(&g_puzzle, cell));
        /* Steps to the open clue; if both or none are open, none count. */
        steps = 0;
        if ((node->open_clues >> chosen & 1)
            && !(node->open_clues >> (chosen + CLUE_SHIFT) & 1))
            steps = i;
        else if (!(node->open_clues >> chosen & 1)
            && (node->open_clues >> (chosen + CLUE_SHIFT) & 1))
            steps = size - 1 - i;
        cost += steps * g_puzzle.tables.distance_weight;
        if (best >= 0 && (cost > least || (cost == least
                    && line_score(cross) <= line_score(best_cross))))
            continue;
        least = cost;
        best_cross = cross;
        best = cell;
    }
    choice = select_choice(&g_puzzle);
    cell = choice.at[ROW] * size + choice.at[COLUMN];
    if (cell != best || choice.at[DIGIT] != digit)
    {
        fprintf(stderr, "size %d: chose cell %d digit %d, expected %d %d\n",
            size, cell, choice.at[DIGIT], best, digit);
        exit(1);
    }
}

/* Few places for a tall digit, in a line with a good score. */
static void check_hard(int size)
{
    int line, digit, places, score, best = 0, chosen = -1, tall = 0;
    int left = HARD_DIGITS, is_placed;

    for (digit = size - 1; digit >= 0 && left; digit--)
    {
        is_placed = 1;
        for (line = 0; line < 2 * size; line++)
        {
            places = count_unplaced(line, digit);
            if (!places)
                continue;
            is_placed = 0;
            score = SCORE_UNIT * (digit - places)
                + g_puzzle.run.line_scores[line] / HARD_SCORE_SHARE;
            if (chosen >= 0 && score <= best)
                continue;
            best = score;
            chosen = line;
            tall = digit;
        }
        left -= !is_placed;
    }
    assert(chosen >= 0);
    check_place(size, chosen, tall);
}

static void check(int size)
{
    const t_node_state *node = g_puzzle.run.cur_node;
    int line, chosen = -1, digit, any_open = 0;

    for (line = 0; line < 2 * size; line++)
    {
        assert(node->open_cells[line] == count_open(line));
        assert((node->unfilled_lines >> line & 1) == (count_open(line) > 0));
        any_open |= count_open(line) && is_open(node, line);
    }
    for (line = 0; line < 2 * size; line++)
        if (count_open(line) && (!any_open || is_open(node, line))
            && (chosen < 0 || line_score(line) > line_score(chosen)))
            chosen = line;
    digit = size - 1;
    while (count_places(chosen, digit) <= 1)
        digit--;
    g_puzzle.run.dead_ends = next_rand(g_puzzle.tables.restart_dead_ends);
    check_place(size, chosen, digit);
    g_puzzle.run.dead_ends = g_puzzle.tables.restart_dead_ends;
    check_hard(size);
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
            {
                g_puzzle.tables.clue_weight = run % 3 * SCORE_UNIT;
                g_puzzle.tables.distance_weight = run % 3 * 4 * SCORE_UNIT;
            }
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
            if (!place_singles(&g_puzzle)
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
                if (!has_candidate(&g_puzzle, DIGIT,
                        candidate_of(size, cell, digit)))
                    continue;
                remove_digits(&g_puzzle, cell, 1 << digit);
                if (!place_singles(&g_puzzle))
                    break;
                g_puzzle.run.cur_node->open_clues &= ~(1ull << (next_rand(2 * size)
                        + next_rand(2) * CLUE_SHIFT));
                if (g_puzzle.run.cur_node->unfilled_lines)
                    check(size);
            }
            free_solution_storage(&g_puzzle);
        }
    return 0;
}
