/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   work_instrumentation_micro_clock.c                 :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/22 19:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/11/22 19:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "search_timeout.h"

#if defined(WORK_INSTRUMENTED) && defined(WORK_MICRO_TIMING)

void	work_micro_reset_clock(t_work_state *work)
{
	work->micro.clock_failed = 0;
}

int	work_micro_clock_failed(const t_work_state *work)
{
	return (work->micro.clock_failed);
}

unsigned long long	work_micro_now(t_work_state *work)
{
	unsigned long long	now;

	if (search_timeout_cpu_nanoseconds(&now))
		return (now);
	work->micro.clock_failed = 1;
	return (0);
}

#endif
