/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_check_constr_dp.c                            :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/21 19:15:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/03 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "prune_check_constr.h"

/*
** Only the boundary rows are initialised: the fills below overwrite every
** prefix row 1..size and every suffix row 0..size-1 before they are read.
*/
void	init_dp_tables(t_dp_tables *dp, int size)
{
	int	m;

	work_dp_init(size);
	m = -1;
	while (++m <= size)
	{
		dp->pref_max[0][m] = -1;
		dp->pref_min[0][m] = 100;
		dp->suff_max[size][m] = 0;
		dp->suff_min[size][m] = 0;
	}
	dp->pref_max[0][0] = 0;
	dp->pref_min[0][0] = 0;
}

/* Merge the interval [src_min, src_max] into a state; no-op if unreachable. */
void	dp_merge_state(t_dp_bound *dst_max, t_dp_bound *dst_min,
			int src_max, int src_min)
{
	if (src_max == -1)
		return ;
	work_add(WORK_PROPAGATE_DP_UPDATE, 1);
	if (src_max > *dst_max)
		*dst_max = src_max;
	if (src_min < *dst_min)
		*dst_min = src_min;
}

/*
** Output maximum m is reached either by keeping state m with a height <= m,
** or by placing height m on top of any state p < m (one more visible).
** run[0]/run[1] hold the max/min over reachable p < m of row k.
*/
static void	fill_pref_row(t_dp_tables *dp, int domain, int k, int size)
{
	int	run[2];
	int	m;

	run[0] = -1;
	run[1] = 100;
	m = -1;
	while (++m <= size)
	{
		work_add(WORK_DP_PREFIX_CANDIDATE_SCAN, 1);
		dp->pref_max[k + 1][m] = -1;
		dp->pref_min[k + 1][m] = 100;
		if (domain & ((1 << m) - 1))
			dp_merge_state(&dp->pref_max[k + 1][m], &dp->pref_min[k + 1][m],
				dp->pref_max[k][m], dp->pref_min[k][m]);
		if (m > 0 && (domain & (1 << (m - 1))) && run[0] != -1)
			dp_merge_state(&dp->pref_max[k + 1][m], &dp->pref_min[k + 1][m],
				run[0] + 1, run[1] + 1);
		if (dp->pref_max[k][m] > run[0])
			run[0] = dp->pref_max[k][m];
		if (dp->pref_max[k][m] != -1 && dp->pref_min[k][m] < run[1])
			run[1] = dp->pref_min[k][m];
	}
}

void	fill_pref_dp(t_dp_tables *dp, int *cell_domains, int size)
{
	int	k;

	k = -1;
	while (++k < size)
		fill_pref_row(dp, cell_domains[k], k, size);
}
