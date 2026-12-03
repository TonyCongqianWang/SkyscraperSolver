/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_check_constr_support.c                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/03 12:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/03 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "prune_check_constr.h"

/* Bitmask of visible counts lo..hi, clipped to 0..size; 0 when empty. */
int	dp_count_range_mask(int lo, int hi, int size)
{
	if (lo < 0)
		lo = 0;
	if (hi > size)
		hi = size;
	if (lo > hi)
		return (0);
	return (((1 << (hi + 1)) - 1) & ~((1 << lo) - 1));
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
		if (dp->pref_max[i][m] != -1 && dp->suff_max[i + 1][m] != -1
			&& dp->pref_min[i][m] + dp->suff_min[i + 1][m]
			<= args->target_clue
			&& args->target_clue
			<= dp->pref_max[i][m] + dp->suff_max[i + 1][m])
			return (m);
	}
	return (-1);
}

/*
** A new record v from incoming maximum m < v: some prefix count interval
** in the running union must meet [clue - 1 - suff_max, clue - 1 - suff_min].
** The union is the exact set of counts covered by those intervals.
*/
int	dp_record_supported(t_prune_args *args, int i, int v, int prefix_union)
{
	t_dp_tables	*dp;
	int			need;

	dp = args->dp;
	work_add(WORK_DP_CANDIDATE_CHECK, 1);
	if (dp->suff_max[i + 1][v] == -1)
		return (0);
	need = dp_count_range_mask(args->target_clue - 1
			- dp->suff_max[i + 1][v], args->target_clue - 1
			- dp->suff_min[i + 1][v], args->size);
	return ((prefix_union & need) != 0);
}

/* Add the prefix count interval of incoming maximum m to the union. */
int	dp_extend_prefix_union(t_prune_args *args, int i, int m,
		int prefix_union)
{
	t_dp_tables	*dp;

	dp = args->dp;
	if (dp->pref_max[i][m] == -1)
		return (prefix_union);
	return (prefix_union | dp_count_range_mask(dp->pref_min[i][m],
		dp->pref_max[i][m], args->size));
}
