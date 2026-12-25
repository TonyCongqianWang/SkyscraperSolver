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
# include "bit_ops.h"
# include "placement.h"

/*
** Removes the candidates that a check ruled out from the views across the line.
** Bit x of byte y of lost is a spot of the line's layer: layer x of the other
** view of lines has it, and layer y of the view of the digits. For lines off
** the border. Goes through all layers, as branches would cost more.
*/
static inline __attribute__((always_inline)) void
	remove_from_square(t_solver_state *puzzle, int view, int layer, t_u64 lost)
{
	t_node_state	*node;
	int				i;

	node = puzzle->run.cur_node;
	i = -1;
	while (++i < MAX_SIZE - 1)
	{
		node->layers[!view][i] &= ~((lost >> i & BYTE_ONES) << layer);
		work_add(&puzzle->work, WORK_DOMAIN_INVALIDATION,
			bit_count(lost >> 8 * i & 0xff));
	}
	i = -1;
	while (view == ROW && ++i < MAX_SIZE - 1)
		node->layers[DIGIT][i] &= ~((lost >> 8 * i & 0xff) << 8 * layer);
	while (view == COLUMN && ++i < MAX_SIZE - 1)
		node->layers[DIGIT][i]
			&= ~(spread_bits(lost >> 8 * i & 0xff) << layer);
}

/* The same one by one, for all lines and also for spots of the border. */
static inline __attribute__((always_inline)) void
	remove_each(t_solver_state *puzzle, int line, int part, t_u64 lost)
{
	int	view;

	view = line >= puzzle->run.size;
	while (lost)
	{
		remove_candidate(puzzle, get_candidate(view, line - view
				* puzzle->run.size, part, lowest_long_bit(lost)), view);
		lost &= lost - 1;
	}
}

/*
** Removes lost[0] of the square and lost[1] of the border. The line's own layer
** loses all at once.
*/
static inline __attribute__((always_inline)) void
	remove_lost(t_solver_state *puzzle, int line, const t_u64 *lost)
{
	t_node_state	*node;
	int				view;
	int				layer;

	node = puzzle->run.cur_node;
	view = line >= puzzle->run.size;
	layer = line - view * puzzle->run.size;
	node->layers[view][layer] &= ~lost[0];
	node->layers[BORDER][layer] &= ~(lost[1] << BORDER_BITS * view);
	if (layer < MAX_SIZE - 1)
		remove_from_square(puzzle, view, layer, lost[0]);
	else
		remove_each(puzzle, line, 0, lost[0]);
	remove_each(puzzle, line, 1, lost[1]);
}

#endif
