/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_masks.c                                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/03 12:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/03 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "line_masks.h"
#include "entropy.h"
#include "bit_ops.h"

int	line_cell_idx(int line, int pos, int size)
{
	if (line < size)
		return (pos * size + line);
	return ((line - size) * size + pos);
}

/*
** Next set position strictly after start in the cyclic scan order
** start + 1, ..., size - 1, 0, ..., start - 1; -1 when mask is empty.
** Callers clear visited positions, so start itself is never returned.
*/
int	next_cyclic_pos(int mask, int start)
{
	int	above;

	above = mask & ~((2 << start) - 1);
	if (above)
		return (lowest_bit_idx(above));
	return (lowest_bit_idx(mask));
}

/* Clear one line-digit position and return the remaining position count. */
int	remove_line_position(t_node_state *state, int line, int pos, int val)
{
	t_constrs_state	*constrs;
	int				old_count;

	constrs = &state->domain.constrs;
	constrs->positions[line][val - 1] &= ~(1 << pos);
	old_count = constrs->num_val_positions[line][val - 1];
	state->domain.remaining_entropy
		-= state->solver->constr_entropy_delta[old_count];
	return (--(constrs->num_val_positions[line][val - 1]));
}
