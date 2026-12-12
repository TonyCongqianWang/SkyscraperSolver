/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_support_fwd.c                                 :+:      :+:    :+:   */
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

/* First visit of a position set in this call: clear it and list it. */
static void	reach_state(t_line_support *ls, int level, int next)
{
	if (ls->stamp[next] == ls->gen)
		return ;
	ls->stamp[next] = ls->gen;
	ls->fwd[next] = 0;
	ls->list[level][ls->count[level]] = (short)next;
	ls->count[level]++;
}

/*
** Places height size - k at every admissible free position of mask. A
** left-visible placement moves the counts one row up, a right-visible one
** one column right; valid drops counts beyond the clues and guard bits.
** from and valid are locals: the table stores may alias them.
*/
static void	expand(t_line_support *ls, int k, int mask, t_u32 sides)
{
	int		avail;
	int		pos;
	int		next;
	t_u64	from;
	t_u64	valid;

	work_add(ls->work, WORK_DP_CANDIDATE_CHECK, 1);
	from = ls->fwd[mask];
	valid = ls->valid;
	avail = ls->pos_of[ls->size - k] & ~mask;
	while (avail)
	{
		work_add(ls->work, WORK_DP_PREFIX_CANDIDATE_SCAN, 1);
		pos = lowest_bit_idx(avail);
		avail &= avail - 1;
		next = mask | (1 << pos);
		reach_state(ls, k + 1, next);
		ls->fwd[next] |= (((from << ((sides >> (16 + pos)) & 1)) & valid)
				<< (((sides >> pos) & 1) * ls->stride)) & valid;
	}
}

static void	start_pass(t_line_support *ls)
{
	int	i;

	ls->gen++;
	if (ls->gen == 0)
	{
		i = -1;
		while (++i < (1 << MAX_SIZE))
			ls->stamp[i] = 0;
		ls->gen = 1;
	}
	ls->stamp[0] = ls->gen;
	ls->fwd[0] = 1;
	ls->list[0][0] = 0;
	ls->count[0] = 1;
}

/*
** Reachable position sets, level by level (level k holds the k tallest
** heights). Returns 0 when some height has nowhere left to go.
*/
int	line_support_forward(t_line_support *ls)
{
	int	k;
	int	i;

	if (!ls->has_clue)
		return (1);
	ls->count[ls->size] = 0;
	if (ls->impossible)
		return (0);
	start_pass(ls);
	k = -1;
	while (++k < ls->size)
	{
		ls->count[k + 1] = 0;
		i = -1;
		while (++i < ls->count[k])
			expand(ls, k, ls->list[k][i],
				line_support_sides(ls->list[k][i]));
		if (ls->count[k + 1] == 0)
			return (0);
	}
	return (1);
}
