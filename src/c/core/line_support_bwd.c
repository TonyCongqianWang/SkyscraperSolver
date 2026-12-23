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

/*
** bwd[mask]: reachable counts from which the remaining heights can complete
** the clues; a set without reachable counts has none. A placement is
** supported when it links a reachable count of mask to a completing count
** of the next set. Support is gathered without a branch: whether a placement
** links is close to random.
*/
static int	collect(t_line_support *ls, int mask, int avail)
{
	t_u64	counts;
	t_u64	back;
	t_u64	all;
	int		bit;
	int		supported;

	counts = ls->fwd[mask];
	all = 0;
	supported = 0;
	if (!counts)
		avail = 0;
	while (avail)
	{
		bit = avail & -avail;
		avail ^= bit;
		work_add(ls->work, WORK_DP_SUFFIX_CANDIDATE_SCAN, 1);
		back = (ls->bwd[mask | bit] >> ls->steps[(bit < (mask & -mask))
				+ 2 * (bit > mask)]) & counts;
		all |= back;
		supported |= bit & -(back != 0);
	}
	ls->bwd[mask] = all;
	return (supported);
}

/* The sets of level k, which place height size - k next. */
static int	collect_level(t_line_support *ls, int k, int avail)
{
	int	i;
	int	supported;

	supported = 0;
	i = ls->first[k] - 1;
	while (++i < ls->first[k + 1])
	{
		work_add(ls->work, WORK_PROPAGATE_DP_UPDATE, 1);
		supported |= collect(ls, ls->queue[i], avail & ~ls->queue[i]);
	}
	return (supported);
}

/*
** Fills supp[h] with the positions height h takes in some valid
** permutation, after a forward pass that found one, and clears its tables.
*/
void	line_support_backward(t_line_support *ls)
{
	int	k;
	int	i;

	k = 0;
	while (++k <= ls->size)
		ls->supp[k] = ls->pos_of[k];
	if (!ls->has_clue)
		return ;
	ls->bwd[(1 << ls->size) - 1] = ls->fwd[(1 << ls->size) - 1];
	k = ls->size;
	while (--k > 0)
		ls->supp[ls->size - k] = collect_level(ls, k, ls->pos_of[ls->size - k]);
	i = -1;
	while (++i < ls->first[2])
		if (!ls->bwd[ls->queue[i]])
			ls->supp[ls->size] &= ~ls->queue[i];
	line_support_clear(ls, ls->first[ls->size] + 1);
}
