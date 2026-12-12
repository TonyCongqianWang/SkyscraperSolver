#include "puzzle_init.h"
#include "solution_storage_owned.h"
#include "params_depth_arrays.h"
#include "puzzle_solver.h"
#include "solution_storage.h"
#include "string_interface.h"
#include <assert.h>
#include <stdlib.h>
#include <string.h>

static void	check_initialized(t_solver_state *puzzle, int size)
{
	int	idx;

	assert(puzzle->run.cur_node == &puzzle->run.node_stack[0]);
	assert(puzzle->run.cur_node->solver == puzzle);
	assert(puzzle->run.given_count == 0);
	assert(puzzle->run.cur_node->dirty_lines == 0);
	assert(puzzle->run.cur_node->lookahead_ctx == NULL);
	assert(puzzle->run.cur_node->tree.neg_lookahead_depth == 0);
	assert(puzzle->run.cur_node->tree.lookahead_depth == 0);
	assert(puzzle->run.cur_node->tree.unbounded_depth == 0);
	assert(puzzle->run.provisional_solution == 0);
	assert(puzzle->run.cur_node->search_policy.mode == SEARCH_DFS);
	assert(puzzle->run.cur_node->search_policy.check.run_constr == 1);
	assert(puzzle->run.cur_node->search_policy.check.run_prop == 0);
	assert(puzzle->run.cur_node->search_policy.branch.cache_refresh == CACHE_REFRESH_STALE);
	assert(puzzle->run.cur_node->search_policy.branch.eligibility == CANDIDATES_VALID);
	assert(puzzle->order_stack.top_idx == 0);
	assert(puzzle->order_stack.orders[0].items.count == 0);
		idx = 0;
	while (idx < 2 * size)
	{
		assert(puzzle->run.constraint_pairs[idx].fwd_val == 0);
		assert(puzzle->run.constraint_pairs[idx].bwd_val == 0);
		idx++;
	}
}

int	main(void)
{
	t_solver_state	*puzzle;
	char		clues[] = "1 3 3 0 0 0 0 2 0 0 0 0 0 0 0 0";
	char		grid[] = "1 2 3 4 2 3 4 1 3 4 1 2 4 1 2 3";

	puzzle = malloc(sizeof(*puzzle));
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
	assert(init_puzzle_from_constr_str(puzzle, clues, NULL));
	assert(puzzle->run.constraint_pairs[0].fwd_val == 1);
	assert(puzzle->run.constraint_pairs[0].bwd_val == 0);
	assert(solve_puzzle(puzzle, -1) == 1);
	free_solution_storage(puzzle);
	memset(puzzle, 0, sizeof(*puzzle));
	assert(init_puzzle(puzzle, 4, 1));
	grid[30] = '0';
	assert(set_puzzle_grid_to_str_vals(puzzle, grid));
	assert(solve_puzzle(puzzle, -1) == 1);
	assert(puzzle->run.given_count == 15);
	assert(puzzle->run.cur_node->domain.num_unset == 0);
	assert(effective_depth_bucket(puzzle) == 1);
	free_solution_storage(puzzle);
	free(puzzle);
	return (0);
}
