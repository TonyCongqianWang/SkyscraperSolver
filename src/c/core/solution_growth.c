/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   solution_growth.c                                  :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/26 01:30:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/26 01:30:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "solution_growth.h"
#include "solution_storage.h"

#define GROWTH_FACTOR 8

void	allow_solution_growth(t_solver_state *puzzle, t_sol_count max_sols,
		t_resize resize)
{
	puzzle->run.max_solutions = max_sols;
	puzzle->run.resize = resize;
}

int	grow_solution_storage(t_solver_state *puzzle)
{
	t_sol_count	capacity;
	size_t		bytes;
	void		*storage;
	int			factor;

	factor = GROWTH_FACTOR;
	while (puzzle->run.resize && factor > 1)
	{
		capacity = puzzle->run.max_solutions;
		if (capacity / factor > puzzle->run.storage_capacity)
			capacity = puzzle->run.storage_capacity * factor;
		bytes = solution_storage_size(capacity);
		storage = NULL;
		if (bytes)
			storage = puzzle->run.resize(puzzle->run.solutions, bytes);
		if (storage)
		{
			puzzle->run.solutions = storage;
			puzzle->run.storage_capacity = capacity;
			return (1);
		}
		factor /= 2;
	}
	puzzle->run.is_out_of_memory = 1;
	return (0);
}
