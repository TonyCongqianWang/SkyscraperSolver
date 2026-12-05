/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   cell_bounds.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/30 19:48:43 by towang            #+#    #+#             */
/*   Updated: 2025/01/31 00:17:45 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "cell_bounds.h"
#include "bit_ops.h"

/*
** Smallest and largest admissible value of the cell, read from its domain
** mask. An empty domain yields lb = size and ub = 1.
*/
void	get_cell_bounds(t_node_state *state, int idx, short *lb, short *ub)
{
	int	mask;

	mask = state->domain.valid_val_bmps[idx] & ((1 << state->size) - 1);
	if (mask == 0)
	{
		*lb = state->size;
		*ub = 1;
		return ;
	}
	*lb = lowest_bit_idx(mask) + 1;
	*ub = highest_bit_idx(mask) + 1;
}
