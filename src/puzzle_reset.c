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
#include <stddef.h>
#include <string.h>

/*
** Preserve the stop flag so a concurrent request survives setup. Clear the
** puzzle data while skipping the order cache slots (about 4.5 MB).
** init_order_stacks resets their metadata before use.
*/
void	reset_instance_state(t_solver_state *puzzle)
{
	size_t	start;
	size_t	end;

	start = offsetof(t_solver_state, order_stack);
	end = start + sizeof(puzzle->order_stack);
	memset(puzzle, 0, start);
	memset((char *)puzzle + end, 0, offsetof(t_solver_state, stop) - end);
	puzzle->order_stack.top_idx = 0;
	puzzle->order_stack.built_top = 0;
}

/* No given cells until a grid argument is parsed. */
void	init_given_grid(t_solver_state *puzzle)
{
	int	idx;

	puzzle->given_count = 0;
	idx = 0;
	while (idx < MAX_CELL_COUNT)
		puzzle->given_grid[idx++] = 0;
}
