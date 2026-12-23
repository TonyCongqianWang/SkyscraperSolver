/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_interval_bwd.c                                :+:      :+:    :+:   */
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
** Four lanes of the step from the next level's row to row, the same width one
** level up: marks where the height lands and turns alive into the pairs of
** row. Wider rows come first: they hand their pairs to the narrower intervals
** inside them through the end they share.
*/
static void	retract_lanes(t_interval_solve *restrict is,
				const t_interval_row *restrict next,
				const t_interval_row *restrict row, int lane)
{
	int		left;
	int		right;
	t_u32	hidden;
	t_u32	pairs;

	left = lane - 1;
	while (++left < lane + INTERVAL_BLOCK)
	{
		right = left + is->width;
		pairs = is->alive[is->width][left];
		is->landed_left[left] |= pairs & next->via_left[left];
		is->landed_right[right] |= pairs & next->via_right[left];
		hidden = pairs & next->hidden[left];
		is->landed_inside[left] |= g_interval_inside[is->width][left]
			& -(t_u32)(hidden != 0);
		is->alive[is->width][left] = row->pairs[left] & (hidden
				| (is->shares_right[right] >> is->steps[0])
				| (is->shares_left[left] >> is->steps[1]));
		is->shares_right[right] |= pairs & is->allowed[is->height][left];
		is->shares_left[left] |= pairs & is->allowed[is->height][right];
	}
}

static void	retract_level(t_line_support *restrict ls,
				t_interval_solve *restrict is, int level)
{
	const t_interval_row	*next;
	const t_interval_row	*row;

	is->height = ls->size - level;
	memset(is->shares_right, 0, sizeof(is->shares_right));
	memset(is->shares_left, 0, sizeof(is->shares_left));
	memset(is->landed_inside, 0, sizeof(is->landed_inside));
	memset(is->landed_left, 0, sizeof(is->landed_left));
	memset(is->landed_right, 0, sizeof(is->landed_right));
	is->width = ls->size;
	while (--is->width >= level - (level > 1))
	{
		work_add(ls->work, WORK_DP_CANDIDATE_CHECK, 1);
		next = &ls->interval[level + 1][is->width];
		row = &ls->interval[level][is->width];
		retract_lanes(is, next, row, 0);
		if (ls->size - is->width > INTERVAL_BLOCK)
			retract_lanes(is, next, row, INTERVAL_BLOCK);
	}
}

/* The support of the height just retracted, from its landings. */
static int	collect_support(const t_interval_solve *is)
{
	t_u32	found;
	int		i;

	found = 0;
	i = -1;
	while (++i < INTERVAL_LANES)
	{
		found |= is->landed_inside[i]
			| (g_position_bits[i] & -(t_u32)(is->landed_left[i] != 0))
			| (g_position_bits[i] & -(t_u32)(is->landed_right[i] != 0))
			| (g_position_bits[i + INTERVAL_LANES]
				& -(t_u32)(is->landed_right[i + INTERVAL_LANES] != 0));
	}
	return ((int)found);
}

/* The tallest height is an interval of width 0; the last pass feeds it. */
static int	collect_tallest(const t_line_support *ls,
				const t_interval_solve *is)
{
	t_u32	pairs;
	int		found;
	int		i;

	found = 0;
	i = -1;
	while (++i < ls->size)
	{
		pairs = (is->shares_right[i] >> is->steps[0])
			| (is->shares_left[i] >> is->steps[1]);
		if (pairs & ls->interval[1][0].pairs[i])
			found |= 1 << i;
	}
	return (found);
}

/* Needs a feasible forward pass over at least two heights. */
void	line_interval_backward(t_line_support *ls, t_interval_solve *is)
{
	int	level;

	level = ls->size;
	memset(is->alive, 0, sizeof(is->alive));
	is->alive[level - 1][0] = ls->interval[level][level - 1].pairs[0];
	while (--level > 0)
	{
		retract_level(ls, is, level);
		ls->supp[is->height] = collect_support(is) & ls->pos_of[is->height];
	}
	ls->supp[ls->size] = collect_tallest(ls, is);
}
