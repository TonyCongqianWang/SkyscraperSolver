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
#include <stdlib.h>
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
	size_t required;

	required = solution_storage_size(max_sols);
	if (!required || !storage || bytes < required
		|| (uintptr_t)storage % _Alignof(t_node_state))
		return (0);
	puzzle->solutions_found = 0;
	puzzle->provisional_solution = 0;
	puzzle->max_solutions = max_sols;
	puzzle->solutions = storage;
	puzzle->solutions_owned = 0;
	return (1);
}

/* Compatibility allocation path for CLI, WASM and existing C callers. */
int	init_solution_storage(t_solver_state *puzzle, t_sol_count max_sols)
{
	t_node_state *storage;
	size_t bytes;

	puzzle->solutions = NULL;
	puzzle->solutions_owned = 0;
	bytes = solution_storage_size(max_sols);
	if (!bytes)
		return (0);
	if (max_sols <= 1)
		storage = &puzzle->sol_node_storage;
	else
		storage = malloc(bytes);
	if (!bind_solution_storage(puzzle, max_sols, storage, bytes))
	{
		if (max_sols > 1)
			free(storage);
		return (0);
	}
	puzzle->solutions_owned = (max_sols > 1);
	return (1);
}

void	free_solution_storage(t_solver_state *puzzle)
{
	if (puzzle->solutions_owned)
		free(puzzle->solutions);
	puzzle->solutions = NULL;
	puzzle->solutions_owned = 0;
}

int	store_node_if_solution(t_solver_state *puzzle)
{
	t_registration_kind	kind;

	kind = get_solution_registration(puzzle);
	if (kind == REGISTRATION_NONE)
		return (0);
	if (puzzle->max_solutions <= 1)
		puzzle->solutions[0] = *puzzle->cur_node;
	else
		puzzle->solutions[puzzle->solutions_found] = *puzzle->cur_node;
	work_add(WORK_SOLUTION_COPY, 1);
	puzzle->solutions_found++;
	puzzle->provisional_solution = (kind == REGISTRATION_PROVISIONAL);
	return (1);
}
