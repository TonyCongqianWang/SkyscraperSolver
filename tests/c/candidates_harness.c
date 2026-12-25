/* The candidates under random removals and placements: the three views always
 * describe the same ones, placed cells are counted and mark their lines, every
 * single has been placed, and no solution of the Latin square a removal
 * respects is ever lost. */
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "candidates.h"
#include "candidate_access.h"
#include "root_domain.h"
#include <assert.h>
#include <string.h>

static t_solver_state g_puzzle;
static unsigned int g_rng = 2463534242u;

static int next_rand(int limit)
{
    g_rng ^= g_rng << 13;
    g_rng ^= g_rng >> 17;
    g_rng ^= g_rng << 5;
    return (int)(g_rng % (unsigned int)limit);
}

/* The candidates of a spot in a view: one if it is placed, else several. */
static void check_spots(int view)
{
    int size = g_puzzle.run.size, y, x, layer, count, unplaced;
    int xs = view == COLUMN ? ROW : COLUMN, ys = view == DIGIT ? ROW : DIGIT;
    t_candidate at;

    for (y = 0; y < size; y++)
        for (x = 0; x < size; x++)
        {
            at.at[xs] = x;
            at.at[ys] = y;
            count = 0;
            for (layer = 0; layer < size; layer++)
            {
                at.at[view] = layer;
                count += has_candidate(&g_puzzle, view, at);
                unplaced = is_unplaced(&g_puzzle, view, at);
            }
            assert(unplaced ? count > 1 : count == 1);
        }
}

static void check_node(const int *solution)
{
    const t_node_state *node = g_puzzle.run.cur_node;
    int size = g_puzzle.run.size, unset = 0, cell, digit, view, lines[2];
    int open_cells[MAX_LINE_COUNT] = {0};
    t_candidate at;

    for (cell = 0; cell < size * size; cell++)
    {
        at = candidate_of(size, cell, solution[cell]);
        assert(has_candidate(&g_puzzle, DIGIT, at));
        lines[0] = cell % size;
        lines[1] = size + cell / size;
        if (is_unplaced(&g_puzzle, DIGIT, at))
        {
            unset++;
            open_cells[lines[0]]++;
            open_cells[lines[1]]++;
        }
        else
            assert(node->dirty_lines >> lines[0] & node->dirty_lines >> lines[1]
                & 1);
        for (digit = 0; digit < size; digit++)
            for (view = 0; view < DIGIT; view++)
            {
                at.at[DIGIT] = digit;
                assert(has_candidate(&g_puzzle, view, at)
                    == has_candidate(&g_puzzle, DIGIT, at));
            }
    }
    for (view = 0; view < VIEW_COUNT; view++)
        check_spots(view);
    assert(!node->unfilled_lines == !unset);
    for (cell = 0; cell < 2 * size; cell++)
    {
        assert(node->open_cells[cell] == open_cells[cell]);
        assert((node->unfilled_lines >> cell & 1) == (open_cells[cell] > 0));
    }
}

/* A shuffled cyclic Latin square of digits. */
static void make_solution(int size, int *solution)
{
    int rows[MAX_SIZE], digits[MAX_SIZE], i, j;

    for (i = 0; i < size; i++)
    {
        j = next_rand(i + 1);
        rows[i] = rows[j];
        rows[j] = i;
        j = next_rand(i + 1);
        digits[i] = digits[j];
        digits[j] = i;
    }
    for (i = 0; i < size * size; i++)
        solution[i] = digits[(rows[i / size] + i % size) % size];
}

static void start(int size)
{
    assert(init_puzzle(&g_puzzle, size, 1));
    init_root_domain(&g_puzzle);
    assert(place_singles(&g_puzzle));
}

static void solve_by_removals(int size)
{
    int solution[MAX_CELL_COUNT], cell, digit;
    t_candidate at;

    make_solution(size, solution);
    start(size);
    check_node(solution);
    while (g_puzzle.run.cur_node->unfilled_lines)
    {
        cell = next_rand(size * size);
        digit = next_rand(size);
        at = candidate_of(size, cell, digit);
        if (!has_candidate(&g_puzzle, DIGIT, at)
            || !is_unplaced(&g_puzzle, DIGIT, at))
            continue;
        if (digit != solution[cell])
            remove_candidate(&g_puzzle, at, VIEW_COUNT);
        else if (next_rand(4) == 0)
            place_candidate(&g_puzzle, at);
        assert(place_singles(&g_puzzle));
        check_node(solution);
    }
}

/* A cell without digits, and digits without a place in a line. */
static void contradictions(int size)
{
    int side, i;

    start(size);
    remove_digits(&g_puzzle, size + 1, (1 << size) - 1);
    assert(!place_singles(&g_puzzle));
    for (side = 0; side < 2; side++)
    {
        free_solution_storage(&g_puzzle);
        start(size);
        for (i = 0; i < size; i++)
            remove_candidate(&g_puzzle, side
                ? (t_candidate){{i, size - 1, size - 1}}
                : (t_candidate){{size - 1, i, size - 1}}, VIEW_COUNT);
        assert(!place_singles(&g_puzzle));
    }
    /* The same digit is the only one left in two cells of a line. */
    free_solution_storage(&g_puzzle);
    start(size);
    remove_digits(&g_puzzle, 0, (1 << size) - 2);
    remove_digits(&g_puzzle, size - 1, (1 << size) - 2);
    assert(!place_singles(&g_puzzle));
}

int main(void)
{
    int size, run;

    for (size = 1; size <= MAX_SIZE; size++)
        for (run = 0; run < 200; run++)
        {
            solve_by_removals(size);
            free_solution_storage(&g_puzzle);
            if (size > 1)
                contradictions(size);
            free_solution_storage(&g_puzzle);
        }
    return 0;
}
