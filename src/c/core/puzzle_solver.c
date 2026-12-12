/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   puzzle_solver.c                                    :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:42 by towang            #+#    #+#             */
/*   Updated: 2025/01/31 00:29:27 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "puzzle_solver.h"
#include "search_timeout.h"
#include "tree_search.h"
#include "search_context.h"
#include "grid_interface.h"

/* The given grid, parsed into given_grid, becomes one batch of assignments. */
static int	insert_initial_grid(t_solver_state *puzzle)
{
	t_grid_update	updates[MAX_CELL_COUNT];
	int				count;
	int				idx;

	count = 0;
	idx = -1;
	while (++idx < puzzle->run.squared_size)
	{
		if (puzzle->run.given_grid[idx] != 0)
		{
			updates[count].cell_idx = idx;
			updates[count++].val = puzzle->run.given_grid[idx];
		}
	}
	puzzle->run.given_count = count;
	if (count > 0 && !update_grid(puzzle, GRID_ASSIGN, updates, count))
		return (0);
	return (1);
}

int	solve_puzzle(t_solver_state *puzzle, int max_depth)
{
	search_timeout_init(&puzzle->timeout, &puzzle->work, &puzzle->work_model);
	if (search_timeout_failed(&puzzle->timeout) || !insert_initial_grid(puzzle))
		return (0);
	if (max_depth >= 0)
		set_search_bounds(puzzle->run.cur_node, max_depth,
			puzzle->run.squared_size - max_depth);
	tree_search(puzzle);
	return (puzzle->run.solutions_found);
}
