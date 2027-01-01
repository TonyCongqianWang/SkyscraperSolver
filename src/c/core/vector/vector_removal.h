/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   vector_removal.h                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef VECTOR_REMOVAL_H
# define VECTOR_REMOVAL_H
# include "puzzle_structs.h"
# include "byte_vectors.h"

/* See vectors.h. */

/* What the view of the digits loses in the square. */
static inline __attribute__((always_inline)) void
	find_lost_cells(int view, int layer, t_u64 lost, t_longs *cells)
{
	t_bytes	bits;
	t_bytes	halves[2];
	int		i;

	i = -1;
	while (view == ROW && ++i < 4)
		cells[i] = ((t_longs){lost, lost >> 8} >> 16 * i & 0xff)
			<< 8 * layer;
	if (view == ROW)
		return ;
	halves[0] = (t_bytes)(t_longs){lost};
	halves[0] = low_units(halves[0], halves[0], BYTES);
	halves[1] = high_units(halves[0], halves[0], SHORTS);
	halves[0] = low_units(halves[0], halves[0], SHORTS);
	bits = (t_bytes)((t_longs){0} + 0x8040201008040201ULL);
	while (++i < 4)
	{
		cells[i] = (t_longs)low_units(halves[i / 2], halves[i / 2], INTS);
		if (i % 2)
			cells[i] = (t_longs)high_units(halves[i / 2], halves[i / 2], INTS);
		cells[i] = (t_longs)(((t_bytes)cells[i] & bits) == bits)
			& ((t_longs){0} + (t_u64)(BYTE_ONES << layer));
	}
}

/* All layers, two at a time, as branches would cost more. */
static inline __attribute__((always_inline)) void
	remove_across(t_node_state *node, int view, int layer,
		const t_u64 *lost)
{
	t_longs	cells[4];
	t_longs	lines;
	t_longs	last;
	t_longs	*layers;
	int		i;

	find_lost_cells(view, layer, lost[0], cells);
	i = -1;
	while (++i < 4)
	{
		layers = (t_longs *)node->layers[2 * i];
		lines = ((t_longs){lost[0], lost[0] >> 1} >> 2 * i & BYTE_ONES)
			<< layer;
		last = ((t_longs){lost[1], lost[1] >> 1} >> 2 * i & 1)
			<< (BORDER_BITS * DIGIT + BORDER_SIDE * view + layer);
		layers[0] &= ~(t_longs)low_units((t_bytes)(lines * (view == ROW)),
				(t_bytes)(lines * (view == COLUMN)), LONGS);
		layers[1] &= ~(t_longs)low_units((t_bytes)cells[i], (t_bytes)last,
				LONGS);
		layers[2] &= ~(t_longs)high_units((t_bytes)(lines * (view == ROW)),
				(t_bytes)(lines * (view == COLUMN)), LONGS);
		layers[3] &= ~(t_longs)high_units((t_bytes)cells[i], (t_bytes)last,
				LONGS);
	}
	node->layers[MAX_SIZE - 1][!view] &= ~(spread_bits(lost[1]) << layer);
}

#endif
