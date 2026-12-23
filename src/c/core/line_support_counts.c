/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_support_counts.c                              :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/08 12:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/08 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "line_support.h"

/*
** Count pairs are packed as bit lc * (clues[1] + 1) + rc. The tables hold
** the pairs that can still reach the clue of a side, by the number of free
** positions there: the shorter heights fill them all, so between one and
** all of them will be seen, and with none left the count is final.
*/
static void	setup_left(t_line_support *ls, int clue, int width)
{
	int	free;
	int	low;

	ls->steps[1] = width;
	free = -1;
	while (++free < ls->size)
	{
		low = clue - free;
		if (low < 0)
			low = 0;
		ls->left_ok[free] = ((t_u64)1 << ((clue + (free == 0)) * width))
			- ((t_u64)1 << (low * width));
	}
}

static void	setup_right(t_line_support *ls, const int *clues, t_u64 column)
{
	int	free;
	int	low;

	ls->steps[2] = 1;
	free = 0;
	while (++free <= clues[0])
		column |= column << (clues[1] + 1);
	free = -1;
	while (++free < ls->size)
	{
		low = clues[1] - free;
		if (low < 0)
			low = 0;
		ls->right_ok[free] = column * (((t_u64)1
					<< (clues[1] + (free == 0))) - ((t_u64)1 << low));
	}
}

/* A side without a clue is not counted: its step is 0 and all pairs pass. */
void	line_support_setup_counts(t_line_support *ls, const int *clues)
{
	int	free;

	free = -1;
	while (!clues[0] && ++free < ls->size)
		ls->left_ok[free] = ~(t_u64)0;
	while (!clues[1] && ++free < ls->size)
		ls->right_ok[free] = ~(t_u64)0;
	ls->steps[0] = 0;
	ls->steps[1] = 0;
	ls->steps[2] = 0;
	if (clues[0])
		setup_left(ls, clues[0], clues[1] + 1);
	if (clues[1])
		setup_right(ls, clues, 1);
}
