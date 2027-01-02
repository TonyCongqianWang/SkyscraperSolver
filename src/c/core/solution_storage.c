/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   solution_storage.c                                 :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:51:38 by towang            #+#    #+#             */
/*   Updated: 2025/01/31 00:38:53 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "solution_storage.h"
#include "solution_growth.h"
#include "candidate_rows.h"
#include "solution_grid.h"
#include <stdint.h>

size_t	solution_storage_size(t_sol_count max_sols)
{
	if (max_sols <= 1)
		return (sizeof(t_solution));
	if (max_sols > SIZE_MAX / sizeof(t_solution))
		return (0);
	return ((size_t)max_sols * sizeof(t_solution));
}

int	bind_solution_storage(t_solver_state *puzzle, t_sol_count max_sols,
		t_solution *storage, size_t bytes)
{
	size_t	required;

	required = solution_storage_size(max_sols);
	if (!puzzle || !required || !storage || bytes < required
		|| (uintptr_t)storage % _Alignof(t_solution))
		return (0);
	puzzle->run.solutions_found = 0;
	puzzle->run.max_solutions = max_sols;
	puzzle->run.solutions = storage;
	puzzle->run.solutions_owned = 0;
	puzzle->run.is_out_of_memory = 0;
	puzzle->run.storage_capacity = max_sols;
	puzzle->run.resize = NULL;
	return (1);
}

int	solution_limit_reached(const t_solver_state *puzzle)
{
	return (puzzle->run.max_solutions > 0
		&& puzzle->run.solutions_found >= puzzle->run.max_solutions);
}

void	store_solution(t_solver_state *puzzle)
{
	t_solution	*solution;

	if (puzzle->run.max_solutions > 1
		&& puzzle->run.solutions_found == puzzle->run.storage_capacity
		&& !grow_solution_storage(puzzle))
		return ;
	solution = puzzle->run.solutions;
	if (puzzle->run.max_solutions > 1)
		solution += puzzle->run.solutions_found;
	else if (puzzle->run.max_solutions == 0)
		add_candidates(puzzle->run.cur_node, puzzle->run.size,
			&puzzle->run.solution_rows);
	copy_grid(puzzle->run.cur_node, puzzle->run.size, solution->values);
	work_add(&puzzle->work, WORK_SOLUTION_COPY, 1);
	puzzle->run.solutions_found++;
}
