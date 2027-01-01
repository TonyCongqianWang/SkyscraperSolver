#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "root_domain.h"
#include "candidate_access.h"
#include "puzzle_solver.h"
#include "solution_storage.h"
#include "string_interface.h"
#include <assert.h>
#include <stdlib.h>
#include <string.h>

static void	check_initialized(t_solver_state *puzzle, int size)
{
	int	idx;

	idx = 0;
	while (idx < 2 * size)
	{
		assert(puzzle->run.clues[idx][0] == 0);
		assert(puzzle->run.clues[idx][1] == 0);
		assert(puzzle->run.failures[idx] == 0);
		assert(puzzle->run.failure_scores[idx / size][idx % size] == 0);
		idx++;
	}
}

int	main(void)
{
	t_solver_state	*puzzle;
	char		clues[] = "1 3 3 0 0 0 0 2 0 0 0 0 0 0 0 0";
	char		grid[] = "1 2 3 4 2 3 4 1 3 4 1 2 4 1 2 3";

	puzzle = aligned_alloc(_Alignof(t_solver_state), sizeof(*puzzle));
	assert(puzzle != NULL);
	memset(puzzle, 0xa5, sizeof(*puzzle));
	init_puzzle(puzzle, 4, 1);
	check_initialized(puzzle, 4);
	assert(set_puzzle_grid_to_str_vals(puzzle, grid));
	assert(puzzle->run.given_grid[0] == 1);
	assert(puzzle->run.given_grid[15] == 3);
	free_solution_storage(puzzle);
	init_puzzle(puzzle, 4, 1);
	check_initialized(puzzle, 4);
	free_solution_storage(puzzle);
	memset(puzzle, 0xa5, sizeof(*puzzle));
	assert(init_puzzle_from_constr_str(puzzle, clues, 1) == 1);
	assert(puzzle->run.clues[0][0] == 1 && puzzle->run.clues[0][1] == 0);
	assert(puzzle->run.clues[3][1] == 2);
	init_root_domain(puzzle);
	assert(puzzle->run.cur_node->dirty_lines == 0);
	assert(puzzle->run.cur_node->open_clues
		== (6u | 1ull << (CLUE_SHIFT + 3)));
	assert(cell_digits(puzzle, 0) == 1 << 3);
	assert(puzzle->run.cur_node->unfilled_lines == 0xffu);
	solve_puzzle(puzzle);
	assert(puzzle->run.solutions_found == 1);
	free_solution_storage(puzzle);
	memset(puzzle, 0, sizeof(*puzzle));
	assert(init_puzzle(puzzle, 4, 1));
	grid[30] = '0';
	assert(set_puzzle_grid_to_str_vals(puzzle, grid));
	solve_puzzle(puzzle);
	assert(puzzle->run.solutions_found == 1);
	assert(puzzle->run.cur_node->unfilled_lines == 0);
	free_solution_storage(puzzle);
	free(puzzle);
	return (0);
}
