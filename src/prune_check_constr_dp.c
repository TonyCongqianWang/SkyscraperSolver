/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_check_constr_dp.c                            :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/21 19:15:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/08 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "prune_check_constr.h"

/*
** Only the boundary rows are initialised: the fills below overwrite every
** prefix row 1..size and every suffix row 0..size-1 before they are read.
** Masks hold the exact set of reachable visible counts (bit c = count c).
*/
void	init_dp_tables(t_dp_tables *dp, int size)
{
	int	m;

	work_dp_init(size);
	m = -1;
	while (++m <= size)
	{
		dp->pref[0][m] = 0;
		dp->suff[size][m] = 1;
	}
	dp->pref[0][0] = 1;
}

/* Merge the count set src into a state; no-op if src is unreachable. */
void	dp_merge_state(t_dp_mask *dst, int src)
{
	if (src == 0)
		return ;
	work_add(WORK_PROPAGATE_DP_UPDATE, 1);
	*dst |= (t_dp_mask)src;
}

/*
** Output maximum m is reached either by keeping state m with a height <= m,
** or by placing height m on top of any state p < m (one more visible).
** run holds the union of count sets over reachable p < m of row k.
*/
static void	fill_pref_row(t_dp_tables *dp, int domain, int k, int size)
{
	int	run;
	int	m;

	run = 0;
	m = -1;
	while (++m <= size)
	{
		work_add(WORK_DP_PREFIX_CANDIDATE_SCAN, 1);
		dp->pref[k + 1][m] = 0;
		if (domain & ((1 << m) - 1))
			dp_merge_state(&dp->pref[k + 1][m], dp->pref[k][m]);
		if (m > 0 && (domain & (1 << (m - 1))))
			dp_merge_state(&dp->pref[k + 1][m], run << 1);
		run |= dp->pref[k][m];
	}
}

void	fill_pref_dp(t_dp_tables *dp, int *cell_domains, int size)
{
	int	k;

	k = -1;
	while (++k < size)
		fill_pref_row(dp, cell_domains[k], k, size);
}
