/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_table_match.c                                 :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:42 by towang            #+#    #+#             */
/*   Updated: 2026/06/10 11:03:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "line_table.h"
#include "bit_ops.h"
#include "work_instrumentation.h"

static void	keep_row(t_line_match *restrict match, int bit)
{
	const t_u64	*row;
	int			i;

	row = match->rows + bit * match->words;
	i = 0;
	while (i < match->words)
	{
		match->alive[i] &= row[i];
		match->alive[i + 1] &= row[i + 1];
		i += 2;
	}
}

void	match_drop_row(t_work_state *work, t_line_match *restrict match,
			int bit)
{
	const t_u64	*row;
	int			i;

	work_add(work, WORK_DP_CANDIDATE_CHECK, 1);
	row = match->rows + bit * match->words;
	i = 0;
	while (i < match->words)
	{
		match->alive[i] &= ~row[i];
		match->alive[i + 1] &= ~row[i + 1];
		i += 2;
	}
}

/*
** A height with one position left keeps only that row, which rules the
** position out for the others: returns the other missing placements.
*/
t_u64	match_fixed(const t_line_support *ls, t_line_match *match)
{
	t_u64	missing;
	int		fixed;
	int		h;

	fixed = 0;
	h = 0;
	while (++h <= ls->size)
	{
		if (ls->pos_of[h] & (ls->pos_of[h] - 1))
			continue ;
		work_add(ls->work, WORK_DP_CANDIDATE_CHECK, 1);
		fixed |= ls->pos_of[h];
		keep_row(match, (h - 1) * ls->size + lowest_bit_idx(ls->pos_of[h]));
	}
	missing = 0;
	while (--h > 0)
		if (ls->pos_of[h] & (ls->pos_of[h] - 1))
			missing |= (t_u64)(~(ls->pos_of[h] | fixed)
					& ((1 << ls->size) - 1)) << ((h - 1) * ls->size);
	return (missing);
}

/*
** Settles each open placement by its row: supported when some matching
** permutation uses it. Returns the supported ones.
*/
static t_u64	settle_open(const t_line_match *match, t_u64 open)
{
	const t_u64	*row;
	t_u64		found;
	int			i;

	found = 0;
	while (open)
	{
		row = match->rows + lowest_bit_u64(open) * match->words;
		i = 0;
		while (i < match->words && !(match->alive[i] & row[i]))
			i++;
		if (i < match->words)
			found |= open & -open;
		open &= open - 1;
	}
	return (found);
}

/*
** The wanted placements that some matching permutation uses. The first
** LINE_MATCH_SCAN permutations usually cover them all, which is the fastest
** way to settle them; the rows settle what is left.
*/
t_u64	match_support(const t_line_match *match,
			const t_u64 *placements, t_u64 wanted)
{
	t_u64	support;
	t_u64	alive;
	int		i;
	int		left;

	support = 0;
	left = LINE_MATCH_SCAN;
	i = -1;
	while (++i < match->words)
	{
		alive = match->alive[i];
		while (alive)
		{
			support |= placements[64 * i + lowest_bit_u64(alive)];
			if (support == wanted)
				return (support);
			if (--left == 0)
				return (support | settle_open(match, wanted & ~support));
			alive &= alive - 1;
		}
	}
	return (support);
}
