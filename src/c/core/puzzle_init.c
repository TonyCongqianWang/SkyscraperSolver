/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   puzzle_init.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:53 by towang            #+#    #+#             */
/*   Updated: 2026/06/10 16:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "puzzle_init.h"
#include "size_tables.h"
#include <string.h>

/* Allocation-free initialization; storage must already be bound. */
int	init_puzzle_bound(t_solver_state *puzzle, int size)
{
	if (!puzzle || size < 1 || size > MAX_SIZE || !puzzle->run.solutions)
		return (0);
	puzzle->run.size = size;
	puzzle->run.squared_size = size * size;
	prepare_size_tables(puzzle);
	puzzle->run.nodes_visited = 0;
	puzzle->run.clue_checks = 0;
	puzzle->run.cells_checked = 0;
	memset(puzzle->run.failures, 0, sizeof(puzzle->run.failures));
	memset(puzzle->run.failure_scores, 0, sizeof(puzzle->run.failure_scores));
	return (1);
}

/* clues: in input order, above, below, left and right of the grid. */
void	set_puzzle_clues(t_solver_state *puzzle, const t_u8 *clues)
{
	int	size;
	int	line;
	int	first;

	size = puzzle->run.size;
	line = -1;
	while (++line < 2 * size)
	{
		first = line + (line >= size) * size;
		puzzle->run.clues[line][0] = clues[first];
		puzzle->run.clues[line][1] = clues[first + size];
	}
}
