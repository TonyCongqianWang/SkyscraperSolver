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
#include "solution_growth.h"
#include "solution_storage.h"
#include <stdlib.h>
#include <string.h>

#define FIRST_CAPACITY 1024

int	init_puzzle(t_solver_state *puzzle, int size, t_sol_count max_sols)
{
	if (size < 1 || size > MAX_SIZE
		|| !init_solution_storage(puzzle, max_sols))
		return (0);
	search_stop_init(&puzzle->stop);
	memset(puzzle->run.clues, 0, sizeof(puzzle->run.clues));
	memset(puzzle->run.given_grid, 0, sizeof(puzzle->run.given_grid));
	return (init_puzzle_bound(puzzle, size));
}

/*
** Allocates the storage for callers that supply none, such as the CLI. It
** grows with the solutions found, so a high limit costs nothing.
*/
int	init_solution_storage(t_solver_state *puzzle, t_sol_count max_sols)
{
	t_solution	*storage;
	t_sol_count	capacity;
	size_t		bytes;

	puzzle->run.solutions = NULL;
	puzzle->run.solutions_owned = 0;
	capacity = max_sols;
	if (capacity > FIRST_CAPACITY)
		capacity = FIRST_CAPACITY;
	bytes = solution_storage_size(capacity);
	if (max_sols <= 1)
		storage = &puzzle->run.single_solution;
	else
		storage = malloc(bytes);
	if (!bind_solution_storage(puzzle, capacity, storage, bytes))
		return (0);
	allow_solution_growth(puzzle, max_sols, realloc);
	puzzle->run.solutions_owned = (storage != &puzzle->run.single_solution);
	return (1);
}

void	free_solution_storage(t_solver_state *puzzle)
{
	if (puzzle->run.solutions && puzzle->run.solutions_owned)
		free(puzzle->run.solutions);
	puzzle->run.solutions = NULL;
	puzzle->run.solutions_owned = 0;
}
