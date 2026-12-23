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

#include "work_instrumentation.h"
#include "solution_storage.h"
#include <stdint.h>

size_t	solution_storage_size(t_sol_count max_sols)
{
	if (max_sols <= 1)
		return (sizeof(t_node_state));
	if (max_sols > SIZE_MAX / sizeof(t_node_state))
		return (0);
	return ((size_t)max_sols * sizeof(t_node_state));
}

int	bind_solution_storage(t_solver_state *puzzle, t_sol_count max_sols,
		t_node_state *storage, size_t bytes)
{
	size_t	required;

	required = solution_storage_size(max_sols);
	if (!puzzle || !required || !storage || bytes < required
		|| (uintptr_t)storage % _Alignof(t_node_state))
		return (0);
	puzzle->run.solutions_found = 0;
	puzzle->run.max_solutions = max_sols;
	puzzle->run.solutions = storage;
	puzzle->run.solutions_owned = 0;
	return (1);
}

int	store_node_if_solution(t_solver_state *puzzle)
{
	const t_node_state	*node;

	node = puzzle->run.cur_node;
	if (node->domain.is_invalid || !node->domain.is_complete
		|| solution_limit_reached(puzzle))
		return (0);
	if (puzzle->run.max_solutions <= 1)
		puzzle->run.solutions[0] = *node;
	else
		puzzle->run.solutions[puzzle->run.solutions_found]
			= *node;
	work_add(&puzzle->work, WORK_SOLUTION_COPY, 1);
	puzzle->run.solutions_found++;
	return (1);
}
