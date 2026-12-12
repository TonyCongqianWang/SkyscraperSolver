/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   puzzle_reset.c                                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:53 by towang            #+#    #+#             */
/*   Updated: 2026/06/10 16:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "puzzle_init.h"
#include <string.h>

/*
** Starts a new puzzle on the instance, member by member (puzzle_structs.h):
** clears the per-puzzle state, the line-support workspace and the budget
** (none until the caller sets one), and resets the order stack's metadata
** while keeping its storage (about 4.5 MB). The pending stop request is
** kept, so a concurrent request survives setup.
*/
void	reset_instance_state(t_solver_state *puzzle)
{
	memset(&puzzle->run, 0, sizeof(puzzle->run));
	puzzle->order_stack.top_idx = 0;
	puzzle->order_stack.built_top = 0;
	memset(&puzzle->line_support, 0, sizeof(puzzle->line_support));
	memset(&puzzle->timeout, 0, sizeof(puzzle->timeout));
}

/* No given cells until a grid argument is parsed. */
void	init_given_grid(t_solver_state *puzzle)
{
	int	idx;

	puzzle->run.given_count = 0;
	idx = 0;
	while (idx < MAX_CELL_COUNT)
		puzzle->run.given_grid[idx++] = 0;
}
