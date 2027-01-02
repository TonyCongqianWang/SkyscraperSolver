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
# include "vector/vectors.h"
# include "bit_ops.h"
# include "placement.h"

/*
** Removes the lost candidates from the views across the line, for the last line
** of size 9. The others take remove_across.
*/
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
			long_bit_count(lost[0]) + long_bit_count(lost[1]));
		return ;
	}
	remove_each(puzzle, view, 0, lost[0]);
	remove_each(puzzle, view, 1, lost[1] << BORDER_SIDE);
}

#endif
