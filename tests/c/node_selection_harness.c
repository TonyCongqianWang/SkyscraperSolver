/* The branching choice against its definition: every valid transition of an
 * unset cell scores by the candidates of its cell, the places of its value
 * in both lines and both lines' entropies; the best one is chosen, ties going
 * to the earlier cell in cell_order and then to the higher value. The solver
 * computes the same sums in 16 bits, several values at a time. */
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "solution_storage.h"
#include "node_selection.h"
#include "grid_availability.h"
#include "grid_interface.h"
#include "fixed_cells.h"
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

static int line_score(const t_node_state *node, int line, int val)
{
    const t_selection_lut *lut = &g_puzzle.tables.selection_lut;

    return lut->line_scores[bit_count(
            node->domain.constrs.positions[line][val - 1])]
        - (int)(lut->entropy_scale * node->domain.digit_entropy[line]);
}

static void check(t_node_state *node, int size)
{
    t_node_transition best = {0}, next;
    int i, cell, val, score, best_score = 0, found = 0;

    for (i = 0; i < size * size; i++)
        for (val = size; val > 0; val--)
        {
            cell = g_puzzle.tables.cell_order[i];
            if (is_cell_fixed(node, cell) || !is_valid_value(node, cell, val))
                continue;
            score = g_puzzle.tables.selection_lut.cell_scores[
                    get_cell_num_valids(node, cell)]
                + line_score(node, cell % size, val)
                + line_score(node, size + cell / size, val);
            if (found && score <= best_score)
                continue;
            found = 1;
            best_score = score;
            best.cell_idx = cell;
            best.cell_val = val;
        }
    init_node_transition(&next);
    if (try_select_transition(&g_puzzle, &next) != found
        || (found && (next.cell_idx != best.cell_idx
                || next.cell_val != best.cell_val)))
    {
        fprintf(stderr, "size %d: chose cell %d value %d, expected %d %d\n",
                size, (int)next.cell_idx, (int)next.cell_val,
                (int)best.cell_idx, (int)best.cell_val);
        exit(1);
    }
}

int main(void)
{
    t_node_state *node;
    int size, run;

    for (size = 2; size <= MAX_SIZE; size++)
        for (run = 0; run < 300; run++)
        {
            if (!init_puzzle(&g_puzzle, size, 1))
                return 2;
            node = g_puzzle.run.cur_node;
            while (!node->domain.is_invalid && !node->domain.is_complete)
            {
                check(node, size);
                set_cell_invalid(&g_puzzle, next_rand(size * size),
                                 1 + next_rand(size));
            }
            free_solution_storage(&g_puzzle);
        }
    return 0;
}
