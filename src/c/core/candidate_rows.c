/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   candidate_rows.c                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "candidate_rows.h"
#include "bit_ops.h"
#include "layer_rows.h"
#include "placement.h"
#include "propagation.h"

void	add_candidates(const t_node_state *node, int size,
			t_candidate_rows *rows)
{
	t_spots	line;
	int		y;

	y = -1;
	while (++y < size)
	{
		line = get_line(node, ROW, y, 1);
		rows->spots[y].square |= line.square;
		rows->spots[y].border |= line.border;
	}
}

static void	remove_spots(t_solver_state *puzzle, int row, int is_border,
						t_u64 spots)
{
	while (spots)
	{
		remove_candidate(puzzle, get_candidate(ROW, row, is_border,
				lowest_long_bit(spots)), VIEW_COUNT);
		spots &= spots - 1;
	}
}

int	keep_only(t_solver_state *puzzle, const t_candidate_rows *rows)
{
	t_spots	line;
	int		y;

	y = -1;
	while (++y < puzzle->run.size)
	{
		line = get_candidates(puzzle->run.cur_node, ROW, y);
		remove_spots(puzzle, y, 0, line.square & ~rows->spots[y].square);
		remove_spots(puzzle, y, 1, line.border & ~rows->spots[y].border
			& ((1 << BORDER_BITS) - 1));
	}
	return (propagate(puzzle));
}
