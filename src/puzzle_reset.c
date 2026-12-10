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
** Clear everything except the order cache slots (about 4.5 MB of the
** state). init_order_stacks resets each slot's state and count, and order
** entries are only read below their count, so the stale arrays are inert.
*/
void	reset_instance_state(t_solver_state *puzzle)
{
	size_t	start;
	size_t	end;

	start = offsetof(t_solver_state, order_stack);
	end = start + sizeof(puzzle->order_stack);
	memset(puzzle, 0, start);
	memset((char *)puzzle + end, 0, sizeof(*puzzle) - end);
	puzzle->order_stack.top_idx = 0;
	puzzle->order_stack.built_top = 0;
}
