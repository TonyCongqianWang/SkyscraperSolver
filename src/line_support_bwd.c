/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_support_bwd.c                                 :+:      :+:    :+:   */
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

/* Positions at or below the highest set bit of mask (0 for 0). */
static int	fill_down(int mask)
{
	mask |= mask >> 1;
	mask |= mask >> 2;
	mask |= mask >> 4;
	mask |= mask >> 8;
	return (mask);
}

/*
** Positions where the next (shorter) height would be seen, given the
** occupied taller positions in mask: bits 0-15 for the left side (left of
** every occupied position), bits 16-31 for the right side. Both sides see
** every position of an empty line.
*/
int	line_support_sides(int mask)
{
	unsigned int	left;
	unsigned int	right;

	left = (unsigned int)(((mask & -mask) - 1) & 0xFFFF);
	right = (unsigned int)(~fill_down(mask) & 0xFFFF);
	return ((int)(left | (right << 16)));
}

/*
** bwd[mask]: counts from which the remaining heights can still complete
** the clues. A placement is supported when it links a reachable count of
** mask to a completing count of the next set. Support is gathered without
** a branch: whether a placement links is close to random.
*/
static void	collect(t_line_support *ls, int k, int mask, int sides)
{
	int		avail;
	int		pos;
	int		supp;
	t_u64	back;
	t_u64	acc;

	work_add(WORK_PROPAGATE_DP_UPDATE, 1);
	acc = 0;
	supp = 0;
	avail = ls->pos_of[ls->size - k] & ~mask;
	while (avail)
	{
		work_add(WORK_DP_SUFFIX_CANDIDATE_SCAN, 1);
		pos = lowest_bit_idx(avail);
		avail &= avail - 1;
		back = ls->bwd[mask | (1 << pos)] >> (((sides >> pos) & 1)
				* ls->stride);
		back = (back >> ((sides >> (16 + pos)) & 1)) & ls->valid;
		acc |= back;
		supp |= ((ls->fwd[mask] & back) != 0) << pos;
	}
	ls->supp[ls->size - k] |= supp;
	ls->bwd[mask] = acc;
}

static int	copy_positions(t_line_support *ls)
{
	int	h;

	h = 0;
	while (++h <= ls->size)
		ls->supp[h] = ls->pos_of[h];
	return (1);
}

/*
** Fills supp[h] with the positions height h takes in some valid
** permutation. Any permutation places every height, so the line is
** feasible exactly when the tallest height has support.
*/
int	line_support_backward(t_line_support *ls)
{
	int	k;
	int	i;

	if (!ls->has_clue)
		return (copy_positions(ls));
	k = 0;
	while (++k <= ls->size)
		ls->supp[k] = 0;
	if (ls->count[ls->size] == 0)
		return (0);
	ls->bwd[(1 << ls->size) - 1] = ls->target;
	k = ls->size;
	while (--k >= 0)
	{
		i = -1;
		while (++i < ls->count[k])
			collect(ls, k, ls->list[k][i],
				line_support_sides(ls->list[k][i]));
	}
	return (ls->supp[ls->size] != 0);
}
