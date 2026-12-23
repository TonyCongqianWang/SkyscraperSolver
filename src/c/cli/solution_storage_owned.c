/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   solution_storage_owned.c                           :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:51:38 by towang            #+#    #+#             */
/*   Updated: 2025/01/31 00:38:53 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "solution_storage_owned.h"
#include "puzzle_init.h"
#include "solution_storage.h"
#include <stdlib.h>
#include <string.h>

int	init_puzzle(t_solver_state *puzzle, int size, t_sol_count max_sols)
{
	if (size < 1 || size > MAX_SIZE
		|| !init_solution_storage(puzzle, max_sols))
		return (0);
	search_stop_init(&puzzle->stop);
	puzzle->run.clued_lines = 0;
	memset(puzzle->run.constraint_pairs, 0,
		sizeof(puzzle->run.constraint_pairs));
	memset(puzzle->run.given_grid, 0, sizeof(puzzle->run.given_grid));
	return (init_puzzle_bound(puzzle, size));
}

/* Compatibility allocation path for CLI, WASM and existing C callers. */
int	init_solution_storage(t_solver_state *puzzle, t_sol_count max_sols)
{
	t_node_state	*storage;
	size_t			bytes;

	puzzle->run.solutions = NULL;
	puzzle->run.solutions_owned = 0;
	bytes = solution_storage_size(max_sols);
	if (!bytes)
		return (0);
	if (max_sols <= 1)
		storage = &puzzle->run.sol_node_storage;
	else
		storage = malloc(bytes);
	if (!bind_solution_storage(puzzle, max_sols, storage, bytes))
	{
		if (storage != &puzzle->run.sol_node_storage)
			free(storage);
		return (0);
	}
	puzzle->run.solutions_owned = (storage != &puzzle->run.sol_node_storage);
	return (1);
}

void	free_solution_storage(t_solver_state *puzzle)
{
	if (puzzle->run.solutions && puzzle->run.solutions_owned)
		free(puzzle->run.solutions);
	puzzle->run.solutions = NULL;
	puzzle->run.solutions_owned = 0;
}
