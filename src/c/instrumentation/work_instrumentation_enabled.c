/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   work_instrumentation_enabled.c                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:51:38 by towang            #+#    #+#             */
/*   Updated: 2025/01/31 00:38:53 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"

#ifdef WORK_INSTRUMENTED

void	work_dp_init(t_work_state *work, int size)
{
	work_add(work, WORK_DP_INIT_CALL, 1);
	work_add(work, WORK_DP_INIT_WRITE, size);
}

void	work_reset(t_work_state *work)
{
	int	i;

	i = 0;
	while (i < WORK_COUNT)
		work->counts[i++] = 0;
	work_micro_reset(work);
}

void	work_add(t_work_state *work, t_work_counter counter,
			unsigned long long amount)
{
	if (counter >= 0 && counter < WORK_COUNT)
		work->counts[counter] += amount;
}

unsigned long long	work_get(const t_work_state *work, t_work_counter counter)
{
	if (counter >= 0 && counter < WORK_COUNT)
		return (work->counts[counter]);
	return (0);
}

void	work_sort_shift(t_work_state *work, t_work_counter compare,
			t_work_counter shift)
{
	work_add(work, compare, 1);
	work_add(work, shift, 1);
}

#endif
