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

#endif
