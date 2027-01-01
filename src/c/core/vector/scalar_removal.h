/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   scalar_removal.h                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SCALAR_REMOVAL_H
# define SCALAR_REMOVAL_H
# include "puzzle_structs.h"
# include "bit_ops.h"

/* See vectors.h. All layers, as branches would cost more. */
static inline __attribute__((always_inline)) void
	remove_across(t_node_state *node, int view, int layer,
		const t_u64 *lost)
{
	t_u64	cells;
	int		i;

	i = -1;
	while (++i < MAX_SIZE - 1)
	{
		cells = lost[0] >> 8 * i & 0xff;
		if (view == ROW)
			cells <<= 8 * layer;
		else
			cells = spread_bits(cells) << layer;
		node->layers[i][!view] &= ~((lost[0] >> i & BYTE_ONES) << layer);
		node->layers[i][DIGIT] &= ~cells;
		node->layers[i][BORDER] &= ~((lost[1] >> i & 1)
				<< (BORDER_BITS * DIGIT + BORDER_SIDE * view + layer));
	}
	node->layers[MAX_SIZE - 1][!view] &= ~(spread_bits(lost[1]) << layer);
}

#endif
