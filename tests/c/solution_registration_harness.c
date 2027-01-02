/* The search as a whole: solutions are stored once, up to the limit, and the
 * number of solutions of random size 4 puzzles (any clues and givens, also
 * contradictory ones) is the one found by trying all 576 Latin squares, and
 * so are the digits of each cell in them. */
#include <assert.h>
#include <string.h>
#include "puzzle_init.h"
#include "solution_storage.h"
#include "solution_storage_owned.h"
#include "puzzle_solver.h"

static t_solver_state puzzle;
static t_solution squares[576];
static unsigned int g_rng = 2463534242u;

static int next_rand(int limit)
{
    g_rng ^= g_rng << 13;
    g_rng ^= g_rng >> 17;
    g_rng ^= g_rng << 5;
    return (int)(g_rng % (unsigned int)limit);
}

static void reset(int size, int limit)
{
    memset(&puzzle, 0, sizeof(puzzle));
    assert(init_puzzle(&puzzle, size, limit));
}

static void check_grid(const t_solution *solution, int size)
{
    int i, j, rows, cols;

    for (i = 0; i < size; ++i)
    {
        rows = 0;
        cols = 0;
        for (j = 0; j < size; ++j)
        {
            rows |= 1 << solution->values[i * size + j];
            cols |= 1 << solution->values[j * size + i];
        }
        assert(rows == (1 << (size + 1)) - 2 && cols == rows);
    }
}

static void test_unique_storage(int limit)
{
    t_sol_count i, j, expected = limit && limit < 576 ? limit : 576;

    reset(4, limit);
    solve_puzzle(&puzzle);
    assert(puzzle.run.solutions_found == expected);
    for (i = 0; limit && i < puzzle.run.solutions_found; ++i)
    {
        check_grid(&puzzle.run.solutions[i], 4);
        for (j = 0; j < i; ++j)
            assert(memcmp(puzzle.run.solutions[i].values,
                    puzzle.run.solutions[j].values, 16) != 0);
        if (expected == 576)
            squares[i] = puzzle.run.solutions[i];
    }
    if (!limit)
        check_grid(&puzzle.run.solutions[0], 4);
    free_solution_storage(&puzzle);
}

/* The clue of an index of set_puzzle_clues: above, below, left, right. */
static int visible(const t_solution *grid, int index)
{
    int k = index % 4, top = 0, count = 0, i, value;

    for (i = 0; i < 4; ++i)
    {
        value = grid->values[index < 4 ? i * 4 + k : index < 8
            ? (3 - i) * 4 + k : index < 12 ? k * 4 + i : k * 4 + 3 - i];
        count += value > top;
        top = value > top ? value : top;
    }
    return count;
}

static void test_random_puzzle(void)
{
    const t_solution *hidden = &squares[next_rand(576)];
    int clues[16], givens[16], i, j, matches, expected = 0;
    t_u8 given_clues[16];
    int digits[16] = {0};
    int clue_odds = next_rand(5), given_odds = next_rand(4);

    for (i = 0; i < 16; ++i)
    {
        clues[i] = next_rand(4) < clue_odds ? visible(hidden, i) : 0;
        givens[i] = next_rand(8) < given_odds ? hidden->values[i] : 0;
        if (next_rand(60) == 0)
            clues[i] = next_rand(5);
        if (next_rand(60) == 0)
            givens[i] = next_rand(5);
    }
    for (j = 0; j < 576; ++j)
    {
        matches = 1;
        for (i = 0; matches && i < 16; ++i)
            matches = (!clues[i] || visible(&squares[j], i) == clues[i])
                && (!givens[i] || squares[j].values[i] == givens[i]);
        expected += matches;
        for (i = 0; matches && i < 16; ++i)
            digits[i] |= 1 << (squares[j].values[i] - 1);
    }
    reset(4, 0);
    for (i = 0; i < 16; ++i)
    {
        given_clues[i] = (t_u8)clues[i];
        puzzle.run.given_grid[i] = givens[i];
    }
    set_puzzle_clues(&puzzle, given_clues);
    solve_puzzle(&puzzle);
    assert(puzzle.run.solutions_found == (t_sol_count)expected);
    for (i = 0; i < 16; ++i)
        assert(get_solution_digits(&puzzle, i / 4, i % 4) == digits[i]);
    free_solution_storage(&puzzle);
}

int main(void)
{
    int run;

    test_unique_storage(0);
    test_unique_storage(1);
    test_unique_storage(2);
    test_unique_storage(10);
    test_unique_storage(575);
    test_unique_storage(576);
    test_unique_storage(600);
    for (run = 0; run < 20000; ++run)
        test_random_puzzle();
    return (0);
}
