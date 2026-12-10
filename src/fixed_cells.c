/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   fixed_cells.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/30 19:48:43 by towang            #+#    #+#             */
/*   Updated: 2025/01/31 00:17:45 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "fixed_cells.h"
#include "bit_ops.h"

/*
** Cells whose value is placed: assign_value sets the bit, so on a valid node
** a fixed cell has a singleton domain and its line peers have lost the value.
** A cell whose domain is down to one value is not fixed until its queued
** single is drained.
*/
int	is_fixed_in(const t_u64 *fixed, int cell)
{
	return ((fixed[cell >> 6] >> (cell & 63)) & 1);
}

int	is_cell_fixed(const t_node_state *state, int cell)
{
	return (is_fixed_in(state->domain.fixed, cell));
}

void	mark_cell_fixed(t_node_state *state, int cell)
{
	state->domain.fixed[cell >> 6] |= (t_u64)1 << (cell & 63);
}

/*
** The placed value of a fixed cell, 0 for a cell that is not fixed. Only
** meaningful on a valid node: removing a fixed cell's own value empties its
** domain (and invalidates the node) while the fixed bit stays set.
*/
int	get_cell_value(const t_node_state *state, int cell)
{
	if (!is_cell_fixed(state, cell))
		return (0);
	return (lowest_bit_idx(state->domain.valid_val_bmps[cell]) + 1);
}

void	clear_fixed_cells(t_node_state *state)
{
	int	i;

	i = -1;
	while (++i < FIXED_WORDS)
		state->domain.fixed[i] = 0;
}
