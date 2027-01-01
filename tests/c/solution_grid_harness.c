/* Stored grids against the candidates of the node, cell by cell, for random
 * digits. Only the view of the digits counts, as all cells are placed. */
#include "puzzle_init.h"
#include "solution_storage.h"
#include "solution_storage_owned.h"
#include "candidate_access.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static t_solver_state g_puzzle;

int main(void)
{
    int size, run, cell, digits[MAX_CELL_COUNT];
    t_u64 *layer;
    t_spot spot;

    srand(1);
    for (size = 1; size <= MAX_SIZE; size++)
        for (run = 0; run < 2000; run++)
        {
            if (!init_puzzle(&g_puzzle, size, 1))
                return 2;
            g_puzzle.run.cur_node = &g_puzzle.run.nodes[0];
            memset(g_puzzle.run.cur_node, 0, sizeof(*g_puzzle.run.cur_node));
            for (cell = 0; cell < size * size; cell++)
            {
                digits[cell] = rand() / 7 % size;
                spot = get_spot(candidate_of(size, cell, digits[cell]), DIGIT);
                layer = g_puzzle.run.cur_node->layers[spot.layer];
                layer[DIGIT] |= g_puzzle.tables.spots[0][spot.y][spot.x];
                layer[BORDER] |= g_puzzle.tables.spots[1][spot.y][spot.x]
                    << BORDER_BITS * DIGIT;
            }
            store_solution(&g_puzzle);
            for (cell = 0; cell < size * size; cell++)
                if (g_puzzle.run.solutions[0].values[cell] != digits[cell] + 1)
                {
                    fprintf(stderr, "size %d cell %d: %d, expected %d\n", size,
                        cell, g_puzzle.run.solutions[0].values[cell],
                        digits[cell] + 1);
                    return 1;
                }
            free_solution_storage(&g_puzzle);
        }
    return 0;
}
