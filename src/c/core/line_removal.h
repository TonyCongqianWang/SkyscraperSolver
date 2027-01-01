/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_removal.h                                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef LINE_REMOVAL_H
# define LINE_REMOVAL_H
# include "puzzle_structs.h"
# include "byte_vectors.h"
# include "bit_ops.h"
# include "placement.h"

/*
** Removes the candidates that a check ruled out from the views across the line.
** Bit x of byte y of lost is a spot of the line's layer: layer x of the other
** view of lines has it, and layer y of the view of the digits. For lines other
** than the last of size 9. Goes through all layers, two at a time, as branches
** would cost more.
**
** What the view of the digits loses in the square.
*/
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

/* digits are those that the last place loses, which are in the border. */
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

/* The same one by one, for the last line of size 9. */
static inline void
	remove_each(t_solver_state *puzzle, int view, int part, t_u64 lost)
{
	while (lost)
	{
		remove_candidate(puzzle, get_candidate(view, MAX_SIZE - 1, part,
				lowest_long_bit(lost)), view);
		lost &= lost - 1;
	}
}

/*
** Removes lost[0] of the square and the digits lost[1] from the last place of
** size 9. The line's own layer loses all at once.
*/
static inline __attribute__((always_inline)) void
	remove_lost(t_solver_state *puzzle, int view, int layer,
		const t_u64 *lost)
{
	t_node_state	*node;

	node = puzzle->run.cur_node;
	node->layers[layer][view] &= ~lost[0];
	node->layers[layer][BORDER] &= ~(lost[1]
			<< (BORDER_BITS * view + BORDER_SIDE));
	if (layer < MAX_SIZE - 1)
	{
		remove_across(node, view, layer, lost);
		work_add(&puzzle->work, WORK_DOMAIN_INVALIDATION,
			__builtin_popcountll(lost[0]) + __builtin_popcountll(lost[1]));
		return ;
	}
	remove_each(puzzle, view, 0, lost[0]);
	remove_each(puzzle, view, 1, lost[1] << BORDER_SIDE);
}

#endif
