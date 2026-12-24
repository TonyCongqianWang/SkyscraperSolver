/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   layer_rows.c                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "candidates.h"
#include "bit_ops.h"

int	get_layer_row(const t_node_state *node, int view, int layer, int y)
{
	t_u64	first;
	t_u64	second;

	first = node->parts[0].layers[view][layer];
	second = node->parts[1].layers[view][layer];
	if (y > 7)
		return (second & ((1 << SIDE_SHIFT) - 1));
	return ((first >> 8 * y & 0xff) | (second >> (SIDE_SHIFT + y) & 1) << 8);
}

/* The bits of a column are one per byte; the product adds them up. */
int	count_digits(const t_node_state *node, int view, int layer, int x)
{
	t_u64	first;
	t_u64	second;

	first = node->parts[0].layers[view][layer];
	second = node->parts[1].layers[view][layer];
	if (x > 7)
		return (bit_count(second >> 8));
	return (((first >> x & BYTE_ONES) * BYTE_ONES >> 56) + (second >> x & 1));
}

/* A line is a column of spots in the view of the lines that cross it. */
int	get_unplaced_digits(const t_node_state *node, int view, int layer)
{
	t_u64	first;
	t_u64	second;

	first = node->parts[0].unplaced[!view];
	second = node->parts[1].unplaced[!view];
	if (layer > 7)
		return (second >> SIDE_SHIFT | (second >> 8 & 1) << 8);
	return (gather_bits(first >> layer & BYTE_ONES)
		| (second >> layer & 1) << 8);
}

/* Row y of the spots without a placed candidate. */
int	get_unplaced_places(const t_node_state *node, int view, int y)
{
	if (y > 7)
		return (node->parts[1].unplaced[view] & ((1 << SIDE_SHIFT) - 1));
	return ((node->parts[0].unplaced[view] >> 8 * y & 0xff)
		| (node->parts[1].unplaced[view] >> (SIDE_SHIFT + y) & 1) << 8);
}
