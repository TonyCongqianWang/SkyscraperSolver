/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_interval_fwd.c                                :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:42 by towang            #+#    #+#             */
/*   Updated: 2026/06/10 11:03:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "line_interval.h"
#include "work_instrumentation.h"
#include <string.h>

/*
** Fills four lanes of the next level's row of is->width. from[0] is the
** next narrower row and from[1] the row of the same width: the height lands
** left of an interval sharing the right end, right of one sharing the left
** end, or hidden inside.
*/
static void	extend_lanes(t_interval_solve *restrict is,
				const t_interval_row *restrict from,
				t_interval_row *restrict to, int lane)
{
	int		i;
	int		left;
	int		right;

	i = -1;
	while (++i < INTERVAL_BLOCK)
	{
		left = lane + i;
		right = left + is->width;
		is->shares_right[right] |= from[0].pairs[left + 1];
		is->shares_left[left] |= from[0].pairs[left];
		to->via_left[left] = (is->shares_right[right]
				& is->allowed[is->height][left]) << is->steps[0];
		to->via_right[left] = (is->shares_left[left]
				& is->allowed[is->height][right]) << is->steps[1];
		to->hidden[left] = from[1].pairs[left]
			& -(t_u32)((is->positions
					& g_interval_inside[is->width][left]) != 0);
		to->pairs[left] = (to->via_left[left] | to->via_right[left]
				| to->hidden[left]) & is->open[is->width][left];
	}
}

static void	extend_level(t_line_support *restrict ls,
				t_interval_solve *restrict is, int level)
{
	const t_interval_row	*from;
	t_interval_row			*to;

	is->height = ls->size - level;
	is->positions = (t_u32)ls->pos_of[is->height];
	memset(is->shares_right, 0, sizeof(is->shares_right));
	memset(is->shares_left, 0, sizeof(is->shares_left));
	is->width = level - 1;
	while (++is->width < ls->size)
	{
		work_add(ls->work, WORK_DP_CANDIDATE_CHECK, 1);
		from = &ls->interval[level][is->width - 1];
		to = &ls->interval[level + 1][is->width];
		extend_lanes(is, from, to, 0);
		if (ls->size - is->width > INTERVAL_BLOCK)
			extend_lanes(is, from, to, INTERVAL_BLOCK);
	}
}

/* 0 when no pair reaches the clues with every height placed. */
int	line_interval_forward(t_line_support *ls, t_interval_solve *is)
{
	int	level;

	level = 0;
	while (++level < ls->size)
		extend_level(ls, is, level);
	return (ls->interval[ls->size][ls->size - 1].pairs[0] != 0);
}
