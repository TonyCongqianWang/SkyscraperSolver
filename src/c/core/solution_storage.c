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
#include "bit_ops.h"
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
	int			cell;

	solution = puzzle->run.solutions;
	if (puzzle->run.max_solutions > 1)
		solution += puzzle->run.solutions_found;
	cell = -1;
	while (++cell < puzzle->run.squared_size)
		solution->values[cell]
			= lowest_bit(puzzle->run.cur_node->cells[cell]) + 1;
	work_add(&puzzle->work, WORK_SOLUTION_COPY, 1);
	puzzle->run.solutions_found++;
}
