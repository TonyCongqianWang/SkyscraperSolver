/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   layer_rows.h                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef LAYER_ROWS_H
# define LAYER_ROWS_H
# include "puzzle_structs.h"
# include "bit_ops.h"

/*
** Spots of a view, whose border may be followed by other bits: those that are
** not placed, and the candidates of a layer that are not placed.
*/
static inline __attribute__((always_inline)) t_spots
	get_unplaced(const t_node_state *node, int view)
{
	return ((t_spots){node->unplaced[view],
		node->unplaced[BORDER] >> BORDER_BITS * view});
}

static inline __attribute__((always_inline)) t_spots
	get_candidates(const t_node_state *node, int view, int layer)
{
	return ((t_spots){node->layers[view][layer] & node->unplaced[view],
		(node->layers[BORDER][layer] & node->unplaced[BORDER])
		>> BORDER_BITS * view});
}

/* Row y of the spots as a mask. */
static inline __attribute__((always_inline)) int
	get_row(t_spots spots, int y)
{
	if (y == MAX_SIZE - 1)
		return (spots.border & ((1 << BORDER_SIDE) - 1));
	return ((spots.square >> 8 * y & 0xff)
		| (spots.border >> (BORDER_SIDE + y) & 1) << 8);
}

/* Column x of them. Its bits are one per byte of the square. */
static inline __attribute__((always_inline)) int
	get_column(t_spots spots, int x)
{
	if (x == MAX_SIZE - 1)
		return ((spots.border >> BORDER_SIDE & 0xff)
			| (spots.border >> x & 1) << 8);
	return (gather_bits(spots.square >> x & BYTE_ONES)
		| (spots.border >> x & 1) << 8);
}

/*
** All candidates of a column or a row of the grid. The placed ones are those in
** the columns of its filled cells. Without has_border the border means nothing.
*/
static inline __attribute__((always_inline)) t_spots
	get_line(const t_node_state *node, int view, int layer, int has_border)
{
	t_spots	line;
	t_u64	filled;

	if (view == ROW)
		filled = ~(t_u64)get_row(get_unplaced(node, DIGIT), layer);
	else
		filled = ~(t_u64)get_column(get_unplaced(node, DIGIT), layer);
	line = get_unplaced(node, view);
	line.square = node->layers[view][layer]
		& (line.square | (filled & 0xff) * BYTE_ONES);
	if (has_border)
		line.border = node->layers[BORDER][layer] >> BORDER_BITS * view
			& (line.border | (filled & ((1 << BORDER_SIDE) - 1))
				| (filled >> (MAX_SIZE - 1) & 1) * 0xff << BORDER_SIDE);
	return (line);
}

#endif
