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

/* Clears the reachable counts of the listed sets for the next line. */
void	line_support_clear(t_line_support *ls, int count)
{
	while (count > 0)
		ls->fwd[ls->queue[--count]] = 0;
}

/*
** Places the next height at every admissible free position of a set. Counts
** of the set that can no longer reach both clues are dropped first. The next
** height is seen from the left on the positions below the lowest occupied
** one (moves[1]) and from the right above the highest, where its bit exceeds
** the whole set (moves[2]). Returns the new end of the queue; a set is
** queued on its first visit, which its cleared counts show, without a
** branch.
*/
static int	expand(t_line_support *ls, int mask, int avail, int end)
{
	t_u64	moves[3];
	t_u64	old;
	int		bit;
	int		next;

	bit = bit_span(mask);
	moves[0] = ls->fwd[mask] & ls->left_ok[(bit & 0xf) - 1]
		& ls->right_ok[ls->size - (bit >> 4)];
	ls->fwd[mask] = moves[0];
	if (!moves[0])
		return (end);
	moves[1] = moves[0] << ls->steps[1];
	moves[2] = moves[0] << ls->steps[2];
	while (avail)
	{
		bit = avail & -avail;
		avail ^= bit;
		work_add(ls->work, WORK_DP_PREFIX_CANDIDATE_SCAN, 1);
		next = mask | bit;
		old = ls->fwd[next];
		ls->queue[end] = (short)next;
		end += (old == 0);
		ls->fwd[next] = old | moves[(bit < (mask & -mask)) + 2 * (bit > mask)];
	}
	return (end);
}

/* The tallest height is seen from both sides wherever it stands. */
static int	place_tallest(t_line_support *ls)
{
	int	avail;
	int	end;

	ls->first[0] = 0;
	ls->first[1] = 0;
	end = 0;
	avail = ls->pos_of[ls->size];
	while (avail)
	{
		ls->queue[end] = (short)(avail & -avail);
		ls->fwd[ls->queue[end++]] = (t_u64)1
			<< (ls->steps[1] + ls->steps[2]);
		avail &= avail - 1;
	}
	ls->first[2] = end;
	return (end);
}

/*
** Reachable position sets, level by level (level k holds the k tallest
** heights, queued from first[k] up to first[k + 1]). Returns 0, with the
** tables cleared, when no permutation meets the rules.
*/
int	line_support_forward(t_line_support *ls)
{
	int		k;
	int		i;
	int		end;
	t_u64	*full;

	if (!ls->has_clue || ls->impossible)
		return (!ls->has_clue);
	end = place_tallest(ls);
	k = 0;
	while (++k < ls->size && end > ls->first[k])
	{
		i = ls->first[k] - 1;
		while (++i < ls->first[k + 1])
		{
			work_add(ls->work, WORK_DP_CANDIDATE_CHECK, 1);
			end = expand(ls, ls->queue[i],
					ls->pos_of[ls->size - k] & ~ls->queue[i], end);
		}
		ls->first[k + 2] = end;
	}
	full = &ls->fwd[(1 << ls->size) - 1];
	*full &= ls->left_ok[0] & ls->right_ok[0];
	if (*full == 0)
		line_support_clear(ls, end);
	return (*full != 0);
}
