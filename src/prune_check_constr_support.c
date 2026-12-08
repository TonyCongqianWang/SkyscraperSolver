/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_check_constr_support.c                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/03 12:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/08 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "prune_check_constr.h"

/* Reverse the low 16 bits: bit c of the result is bit 15 - c of x. */
static int	reverse_u16(int x)
{
	x = ((x >> 1) & 0x5555) | ((x & 0x5555) << 1);
	x = ((x >> 2) & 0x3333) | ((x & 0x3333) << 2);
	x = ((x >> 4) & 0x0F0F) | ((x & 0x0F0F) << 4);
	x = ((x >> 8) & 0x00FF) | ((x & 0x00FF) << 8);
	return (x & 0xFFFF);
}

/*
** Whether some count a in counts_a and b in counts_b give a + b == target.
** Bit j of the shifted reversal is bit target - j of counts_b (zero when
** that index is negative), so the intersection holds exactly such pairs.
*/
int	dp_counts_sum_to(int counts_a, int counts_b, int target)
{
	if (target < 0 || target > 15)
		return (0);
	return ((counts_a & (reverse_u16(counts_b) >> (15 - target))) != 0);
}

/*
** Highest incoming maximum m whose own state (no new record at position i)
** can complete the clue; -1 if none. A candidate v is supported this way
** exactly when v <= m for this m.
*/
int	dp_highest_kept_max(t_prune_args *args, int i)
{
	t_dp_tables	*dp;
	int			m;

	dp = args->dp;
	m = args->size + 1;
	while (--m >= 0)
	{
		work_add(WORK_DP_CANDIDATE_CHECK, 1);
		if (dp_counts_sum_to(dp->pref[i][m], dp->suff[i + 1][m],
				args->target_clue))
			return (m);
	}
	return (-1);
}

/*
** A new record v from incoming maximum m < v: some prefix count in the
** running union plus one plus some suffix count from state v must equal
** the clue. The union is the exact set of prefix counts over m < v.
*/
int	dp_record_supported(t_prune_args *args, int i, int v, int prefix_union)
{
	work_add(WORK_DP_CANDIDATE_CHECK, 1);
	return (dp_counts_sum_to(prefix_union, args->dp->suff[i + 1][v],
			args->target_clue - 1));
}

/* Add the prefix count set of incoming maximum m to the union. */
int	dp_extend_prefix_union(t_prune_args *args, int i, int m,
		int prefix_union)
{
	return (prefix_union | args->dp->pref[i][m]);
}
