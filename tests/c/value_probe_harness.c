#include <assert.h>
#include <string.h>
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "grid_interface.h"
#include "constraint_checking.h"
#include "fixed_cells.h"
#include "value_probe.h"

#define SIZE 6
#define CELLS (SIZE * SIZE)
#define ALL_VALUES ((1u << SIZE) - 1)

static t_solver_state puzzle, copy;
static unsigned int seed;

static int draw(int n)
{
    seed = seed * 1103515245u + 12345u;
    return (int)((seed >> 16) % (unsigned int)n);
}

static void shuffle(int *items)
{
    for (int i = SIZE - 1; i > 0; --i)
    {
        int j = draw(i + 1), t = items[i];
        items[i] = items[j];
        items[j] = t;
    }
}

static int visible(const int *grid, int start, int step)
{
    int top = 0, count = 0;

    for (int i = 0; i < SIZE; ++i)
        if (grid[start + i * step] > top)
        {
            top = grid[start + i * step];
            ++count;
        }
    return count;
}

/* A random Latin square with most of its clues, a few givens and a few more
 * removed candidates, none of which contradicts the square. */
static int make_position(int *grid)
{
    int rows[SIZE] = {0, 1, 2, 3, 4, 5}, cols[SIZE] = {0, 1, 2, 3, 4, 5};
    int values[SIZE] = {1, 2, 3, 4, 5, 6}, i;

    shuffle(rows);
    shuffle(cols);
    shuffle(values);
    for (i = 0; i < CELLS; ++i)
        grid[i] = values[(rows[i / SIZE] + cols[i % SIZE]) % SIZE];
    memset(&puzzle, 0, sizeof(puzzle));
    assert(init_puzzle(&puzzle, SIZE, 0));
    for (i = 0; i < SIZE; ++i)
    {
        t_constraint_pair *col = &puzzle.run.constraint_pairs[i];
        t_constraint_pair *row = &puzzle.run.constraint_pairs[SIZE + i];
        col->fwd_val = draw(4) ? visible(grid, i, SIZE) : 0;
        col->bwd_val = draw(4) ? visible(grid, i + CELLS - SIZE, -SIZE) : 0;
        row->fwd_val = draw(4) ? visible(grid, i * SIZE, 1) : 0;
        row->bwd_val = draw(4) ? visible(grid, i * SIZE + SIZE - 1, -1) : 0;
    }
    for (i = 0; i < 4; ++i)
    {
        int cell = draw(CELLS);
        assert(set_cell_val(&puzzle, cell, grid[cell]));
    }
    for (i = 0; i < 20; ++i)
    {
        int cell = draw(CELLS), value = draw(SIZE) + 1;
        if (value != grid[cell])
            assert(set_cell_invalid(&puzzle, cell, value));
    }
    return !puzzle.run.cur_node->domain.is_complete;
}

/* The probe's definition on a copy: the cell holds only the candidate, the
 * peers have lost it, and nothing propagates. */
static int reference_holds(int cell, int value)
{
    short *domains;
    int bit = 1 << (value - 1), i;

    copy = puzzle;
    copy.run.cur_node = &copy.run.node_stack[0];
    domains = copy.run.cur_node->domain.valid_val_bmps;
    for (i = 0; i < SIZE; ++i)
    {
        domains[i * SIZE + cell % SIZE] &= (short)~bit;
        domains[cell / SIZE * SIZE + i] &= (short)~bit;
    }
    domains[cell] = (short)bit;
    return check_line_clues(&copy, cell % SIZE)
        && check_line_clues(&copy, SIZE + cell / SIZE);
}

static int has_candidate(int cell, int value)
{
    return (puzzle.run.cur_node->domain.valid_val_bmps[cell] >> (value - 1)) & 1;
}

/* Probing to a fixed point keeps the solution, and leaves exactly candidates
 * that the reference accepts. It visits no node and copies no cache. */
static int check_position(const int *grid)
{
    t_node_order *order = puzzle.run.cur_node->order_cache;
    t_node_count failed, runs = 0;
    int cell, value;

    do
    {
        failed = puzzle.run.failed_probe_count;
        run_value_probes(&puzzle, ALL_VALUES);
        assert(puzzle.run.probe_runs_count == ++runs);
        assert(!puzzle.run.cur_node->domain.is_invalid);
    }
    while (puzzle.run.failed_probe_count != failed);
    assert(puzzle.run.nodes_visited == 0 && puzzle.run.node_stack_top == 0);
    assert(puzzle.run.cur_node->tree.depth == 0);
    assert(puzzle.run.cur_node->order_cache == order);
    for (cell = 0; cell < CELLS; ++cell)
    {
        assert(has_candidate(cell, grid[cell]));
        if (!is_cell_fixed(puzzle.run.cur_node, cell))
            for (value = 1; value <= SIZE; ++value)
                assert(!has_candidate(cell, value) || reference_holds(cell, value));
    }
    return puzzle.run.failed_probe_count > 0;
}

/* Only candidates of the given values are probed. */
static void check_value_set(void)
{
    t_domain_state before;
    int cell, candidates = 0;

    before = puzzle.run.cur_node->domain;
    run_value_probes(&puzzle, 0);
    assert(puzzle.run.probe_count == 0);
    assert(memcmp(&before, &puzzle.run.cur_node->domain, sizeof(before)) == 0);
    for (cell = 0; cell < CELLS; ++cell)
        if (!is_cell_fixed(puzzle.run.cur_node, cell))
            candidates += has_candidate(cell, 2);
    run_value_probes(&puzzle, 2u);
    if (puzzle.run.failed_probe_count == 0)
        assert(puzzle.run.probe_count == (t_node_count)candidates);
    assert(puzzle.run.probe_count <= (t_node_count)candidates);
}

/* One height may be seen from the left only in front: with a clue of 1 the
 * first cell must be the tallest, whatever the peers. */
static void check_known_removals(void)
{
    int value;

    memset(&puzzle, 0, sizeof(puzzle));
    assert(init_puzzle(&puzzle, SIZE, 0));
    puzzle.run.constraint_pairs[SIZE].fwd_val = 1;
    run_value_probes(&puzzle, ALL_VALUES & ~(1u << (SIZE - 1)));
    for (value = 1; value < SIZE; ++value)
        assert(!has_candidate(0, value));
    assert(is_cell_fixed(puzzle.run.cur_node, 0));
    assert(get_cell_value(puzzle.run.cur_node, 0) == SIZE);
    assert(puzzle.run.failed_probe_count == SIZE - 1);
    free_solution_storage(&puzzle);
}

int main(void)
{
    int grid[CELLS], i, productive = 0;

    check_known_removals();
    for (i = 0; i < 400; ++i)
    {
        seed = (unsigned int)i + 1;
        if (make_position(grid))
        {
            check_value_set();
            free_solution_storage(&puzzle);
            seed = (unsigned int)i + 1;
            make_position(grid);
            productive += check_position(grid);
        }
        free_solution_storage(&puzzle);
    }
    assert(productive > 100);
    return 0;
}
