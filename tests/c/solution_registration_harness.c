#include <assert.h>
#include <string.h>
#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "puzzle_solver.h"
#include "tree_search.h"
#include "fixed_cells.h"

static t_solver_state puzzle;

static void reset(int size, int limit)
{
    memset(&puzzle, 0, sizeof(puzzle));
    assert(init_puzzle(&puzzle, size, limit));
}

static void check_grid(const t_node_state *node)
{
    int row, col, i, rows, cols;
    int size = node->size;
    assert(node->domain.is_complete && !node->domain.is_invalid);
    for (i = 0; i < size; ++i)
    {
        rows = 0;
        cols = 0;
        for (row = 0; row < size; ++row)
        {
            int v = get_cell_value(node, i * size + row);
            assert(v >= 1 && v <= size);
            rows |= 1 << (v - 1);
        }
        for (col = 0; col < size; ++col)
        {
            int v = get_cell_value(node, col * size + i);
            assert(v >= 1 && v <= size);
            cols |= 1 << (v - 1);
        }
        assert(rows == (1 << size) - 1 && cols == (1 << size) - 1);
    }
}

static void fill_latin(void)
{
    int i;
    for (i = 0; i < puzzle.run.squared_size; ++i)
    {
        int value = (i / puzzle.run.size + i % puzzle.run.size) % puzzle.run.size + 1;
        if (get_cell_value(puzzle.run.cur_node, i) == 0)
            set_cell_val(&puzzle, i, value);
        assert(get_cell_value(puzzle.run.cur_node, i) == value);
    }
    check_grid(puzzle.run.cur_node);
}

/* A complete leaf fills the next slot; at the limit it is not stored. */
static void test_limit(void)
{
    t_sol_info result;

    reset(4, 1);
    fill_latin();
    result = handle_leaf_node(&puzzle);
    assert(result.solutions_registered == 1 && result.exhausted);
    check_grid(&puzzle.run.solutions[0]);
    result = handle_leaf_node(&puzzle);
    assert(result.solutions_registered == 0 && !result.exhausted);
    assert(puzzle.run.solutions_found == 1);
    free_solution_storage(&puzzle);
}

static void test_unique_storage(int limit)
{
    t_sol_count i, j;
    int expected = limit < 576 ? limit : 576;
    reset(4, limit);
    assert(solve_puzzle(&puzzle, -1) == expected);
    assert(puzzle.run.solutions_found == (t_sol_count)expected);
    for (i = 0; i < puzzle.run.solutions_found; ++i)
    {
        check_grid(&puzzle.run.solutions[i]);
        for (j = 0; j < i; ++j)
            assert(memcmp(puzzle.run.solutions[i].domain.valid_val_bmps,
                          puzzle.run.solutions[j].domain.valid_val_bmps,
                          16 * sizeof(short)) != 0);
    }
    free_solution_storage(&puzzle);
}

int main(void)
{
    test_limit();
    test_unique_storage(1);
    test_unique_storage(2);
    test_unique_storage(10);
    test_unique_storage(575);
    test_unique_storage(576);
    test_unique_storage(600);
    return (0);
}
