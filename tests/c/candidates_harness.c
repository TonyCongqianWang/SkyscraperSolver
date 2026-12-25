/* The candidate sets under random removals and placements: the masks by cell
 * and by line and digit always describe the same candidates, placed cells are
 * counted and mark their lines, every single has been placed, and no solution
 * of the Latin square a removal respects is ever lost. */
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "candidates.h"
#include "root_domain.h"
#include <assert.h>
#include <string.h>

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

static void check_node(const int *solution)
{
    const t_node_state *node = g_puzzle.run.cur_node;
    int size = g_puzzle.run.size, unset = 0, cell, digit, side, fixed;
    t_cell at;

    for (cell = 0; cell < size * size; cell++)
    {
        at = g_puzzle.tables.cells[cell];
        assert(at.lines[0] == cell % size && at.lines[1] == size + cell / size);
        fixed = !!(node->cells[cell] & PLACED);
        unset += !fixed;
        assert(node->cells[cell] >> solution[cell] & 1);
        assert(fixed == !(node->cells[cell] & ~PLACED
                & ((node->cells[cell] & ~PLACED) - 1)));
        assert(!fixed || (node->dirty_lines & at.line_bits) == at.line_bits);
        for (digit = 0; digit < size; digit++)
            for (side = 0; side < 2; side++)
                assert((node->cells[cell] >> digit & 1)
                    == (node->places[at.lines[side]][digit]
                        >> at.places[side] & 1));
    }
    assert(!node->unfilled_lines == !unset);
    for (cell = 0; cell < 2 * size; cell++)
        for (digit = 0; digit < size; digit++)
            if (!(node->places[cell][digit] & (node->places[cell][digit] - 1)))
                assert(unset < size * size);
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
    int solution[MAX_CELL_COUNT], cell, digit, side;
    t_cell at;
    t_node_state *node;

    make_solution(size, solution);
    start(size);
    node = g_puzzle.run.cur_node;
    check_node(solution);
    while (node->unfilled_lines)
    {
        cell = next_rand(size * size);
        digit = next_rand(size);
        if (digit == solution[cell] && next_rand(4) == 0)
            queue_single(&g_puzzle, cell, digit);
        else if (digit != solution[cell] && node->cells[cell] >> digit & 1)
        {
            at = g_puzzle.tables.cells[cell];
            side = next_rand(3);
            if (side < 2)
                remove_places(&g_puzzle, at.lines[side], digit,
                    1 << at.places[side]);
            else
                remove_candidates(&g_puzzle, cell, 1 << digit);
        }
        assert(place_singles(&g_puzzle));
        check_node(solution);
    }
}

/* The same digit twice in a line, and a cell without digits. */
static void contradictions(int size)
{
    start(size);
    queue_single(&g_puzzle, 0, 0);
    queue_single(&g_puzzle, size - 1, 0);
    assert(!place_singles(&g_puzzle) && g_puzzle.run.is_invalid);
    free_solution_storage(&g_puzzle);
    start(size);
    remove_candidates(&g_puzzle, 0, (1 << size) - 1);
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
