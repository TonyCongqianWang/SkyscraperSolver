/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_support.c                                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/08 12:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/08 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "line_support.h"
#include "bit_ops.h"

/*
** pos_of[h]: positions whose domain still admits height h. Initialisation
** writes one entry per position and one per admitted height.
*/
static void	setup_positions(t_line_support *ls, const int *dom)
{
	int	h;
	int	p;
	int	rest;

	h = 0;
	while (++h <= ls->size)
		ls->pos_of[h] = 0;
	p = -1;
	while (++p < ls->size)
	{
		ls->dom[p] = dom[p];
		ls->support[p] = 0;
		rest = dom[p] & ((1 << ls->size) - 1);
		while (rest)
		{
			work_add(WORK_DP_INIT_WRITE, 1);
			ls->pos_of[lowest_bit_idx(rest) + 1] |= 1 << p;
			rest &= rest - 1;
		}
	}
}

/*
** A missing clue is bounded by the other one: lc + rc <= size + 1. valid
** keeps rows lc <= lmax and columns rc <= rmax (stride = rmax + 2); target
** holds the counts a complete line must reach.
*/
static void	setup_bounds(t_line_support *ls, const int *clues)
{
	int		lmax;
	int		lc;
	t_u64	row;
	t_u64	goal;

	lmax = ls->size + 1 - clues[1];
	if (clues[0])
		lmax = clues[0];
	ls->stride = ls->size + 3 - clues[0];
	if (clues[1])
		ls->stride = clues[1] + 2;
	row = ((t_u64)1 << (ls->stride - 1)) - 1;
	goal = row;
	if (clues[1])
		goal = (t_u64)1 << clues[1];
	ls->valid = 0;
	ls->target = 0;
	lc = -1;
	while (++lc <= lmax)
	{
		ls->valid |= row << (lc * ls->stride);
		if (clues[0] == 0 || lc == clues[0])
			ls->target |= goal << (lc * ls->stride);
	}
}

/* A line without clues only carries the all-different rule; leave it. */
void	line_support_setup(t_line_support *ls, const int *dom, int size,
			const int *clues)
{
	work_dp_init(size);
	ls->size = size;
	setup_positions(ls, dom);
	ls->has_clue = (clues[0] != 0 || clues[1] != 0);
	ls->impossible = (clues[0] > size || clues[1] > size
			|| clues[0] + clues[1] > size + 1);
	if (ls->has_clue && !ls->impossible)
		setup_bounds(ls, clues);
}

/* Returns 0 when no permutation of the line satisfies its rules. */
int	line_support_solve(t_line_support *ls, const int *dom, int size,
		const int *clues)
{
	line_support_setup(ls, dom, size, clues);
	if (!line_support_forward(ls))
		return (0);
	return (line_support_backward(ls));
}
