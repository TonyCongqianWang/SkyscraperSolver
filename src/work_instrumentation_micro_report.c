/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   work_instrumentation_micro_report.c                :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/22 19:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/11/22 19:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"

#if defined(WORK_INSTRUMENTED) && defined(WORK_MICRO_TIMING)
# include <stdio.h>

void	work_micro_report(void)
{
	int					i;
	unsigned long long	values[4];

	i = -1;
	while (++i < WORK_COUNT)
	{
		work_micro_get(i, values);
		if (!values[1])
			continue ;
		printf("WORK_MICRO v1 counter=%d calls=%llu samples=%llu"
			" ticks=%llu clock_ticks_per_second=1000000000"
			" sampled_volume=%llu\n",
			i, values[0], values[1], values[2], values[3]);
	}
}

#endif
