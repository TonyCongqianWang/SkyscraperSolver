/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_interval.c                                    :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:42 by towang            #+#    #+#             */
/*   Updated: 2026/06/10 11:03:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "line_interval.h"

const t_u32	g_position_bits[2 * INTERVAL_LANES] = {
	0x1, 0x2, 0x4, 0x8, 0x10, 0x20, 0x40, 0x80,
	0x100, 0x200, 0x400, 0x800, 0x1000, 0x2000, 0x4000, 0x8000
};

const t_u32	g_interval_inside[MAX_SIZE][INTERVAL_LANES] = {
{0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0},
{0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0, 0x0},
{0x2, 0x4, 0x8, 0x10, 0x20, 0x40, 0x80, 0x100},
{0x6, 0xc, 0x18, 0x30, 0x60, 0xc0, 0x180, 0x300},
{0xe, 0x1c, 0x38, 0x70, 0xe0, 0x1c0, 0x380, 0x700},
{0x1e, 0x3c, 0x78, 0xf0, 0x1e0, 0x3c0, 0x780, 0xf00},
{0x3e, 0x7c, 0xf8, 0x1f0, 0x3e0, 0x7c0, 0xf80, 0x1f00},
{0x7e, 0xfc, 0x1f8, 0x3f0, 0x7e0, 0xfc0, 0x1f80, 0x3f00},
{0xfe, 0x1fc, 0x3f8, 0x7f0, 0xfe0, 0x1fc0, 0x3f80, 0x7f00}
};

/*
** Pairs that can still reach the clue of a side with free positions left
** there: the shorter heights fill them all, so between one and all of them
** will be seen. step is the distance of consecutive counts in the packing.
*/
static t_u32	reachable_counts(int clue, int free, int step)
{
	int	low;

	low = clue - free;
	if (low < 1)
		low = 1;
	return (((t_u32)1 << ((clue - (free > 0)) * step))
		- ((t_u32)1 << ((low - 1) * step)));
}

/*
** sides[0][p] and sides[1][p]: the pairs allowed to an interval that starts
** or ends at p. Positions outside the line allow none.
*/
static void	setup_sides(int size, const int *clues,
				t_u32 sides[2][2 * MAX_SIZE])
{
	t_u32	column;
	int		stride;
	int		i;

	stride = clues[1] + !clues[1];
	column = 1;
	i = 0;
	while (++i < clues[0])
		column |= column << stride;
	i = -1;
	while (++i < size)
	{
		sides[0][i] = ~(t_u32)0;
		sides[1][size - 1 - i] = ~(t_u32)0;
		if (clues[0])
			sides[0][i] = reachable_counts(clues[0], i, stride);
		if (clues[1])
			sides[1][size - 1 - i] = column
				* reachable_counts(clues[1], i, 1);
	}
	while (i < 2 * MAX_SIZE)
	{
		sides[0][i] = 0;
		sides[1][i++] = 0;
	}
}

/* The tallest height alone is seen from both sides: pair (1, 1), bit 0. */
static void	setup_rows(t_line_support *ls, t_interval_solve *is,
				t_u32 sides[2][2 * MAX_SIZE])
{
	int	width;
	int	lane;

	lane = -1;
	while (++lane < MAX_SIZE)
		ls->interval[1][0].pairs[lane] = sides[0][lane] & sides[1][lane]
			& (ls->pos_of[ls->size] >> lane) & 1;
	width = 0;
	while (++width < ls->size)
	{
		lane = -1;
		while (++lane < INTERVAL_LANES)
		{
			ls->interval[1][width].pairs[lane] = 0;
			is->open[width][lane] = sides[0][lane] & sides[1][lane + width];
		}
	}
}

static void	setup_allowed(const t_line_support *ls, t_interval_solve *is)
{
	t_u32	positions;
	int		height;
	int		i;

	height = 0;
	while (++height < ls->size)
	{
		positions = (t_u32)ls->pos_of[height];
		i = -1;
		while (++i < 2 * INTERVAL_LANES)
			is->allowed[height][i]
				= -(t_u32)((positions & g_position_bits[i]) != 0);
	}
}

int	line_interval_solve(t_line_support *ls, const int *clues)
{
	t_interval_solve	is;
	t_u32				sides[2][2 * MAX_SIZE];

	is.steps[0] = 0;
	if (clues[0])
		is.steps[0] = clues[1] + !clues[1];
	is.steps[1] = (clues[1] != 0);
	setup_sides(ls->size, clues, sides);
	setup_rows(ls, &is, sides);
	setup_allowed(ls, &is);
	if (!line_interval_forward(ls, &is))
		return (0);
	line_interval_backward(ls, &is);
	return (1);
}
