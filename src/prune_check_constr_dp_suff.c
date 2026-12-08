/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_check_constr_dp_suff.c                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/03 12:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/08 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "prune_check_constr.h"

/*
** State m either keeps its maximum with a height <= m, or sees a new record
** x > m. run holds the union of count sets over admissible x > m of row
** k + 1; candidate m is added only after state m has been evaluated.
*/
static void	fill_suff_row(t_dp_tables *dp, int domain, int k, int size)
{
	int	run;
	int	m;

	run = 0;
	m = size + 1;
	while (--m >= 0)
	{
		work_add(WORK_DP_SUFFIX_CANDIDATE_SCAN, 1);
		dp->suff[k][m] = 0;
		dp_merge_state(&dp->suff[k][m], run << 1);
		if (domain & ((1 << m) - 1))
			dp_merge_state(&dp->suff[k][m], dp->suff[k + 1][m]);
		if (m > 0 && (domain & (1 << (m - 1))))
			run |= dp->suff[k + 1][m];
	}
}

void	fill_suff_dp(t_dp_tables *dp, int *cell_domains, int size)
{
	int	k;

	k = size;
	while (--k >= 0)
		fill_suff_row(dp, cell_domains[k], k, size);
}
