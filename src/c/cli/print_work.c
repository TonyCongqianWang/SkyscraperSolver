/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   print_work.c                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/11 12:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/11 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "print_work.h"
#include "work_instrumentation.h"

#ifdef WORK_INSTRUMENTED
# include <stdio.h>
# ifdef WORK_MICRO_TIMING

static void	print_work_micro(const t_work_state *work)
{
	int					i;
	unsigned long long	values[4];

	i = -1;
	while (++i < WORK_COUNT)
	{
		work_micro_get(work, i, values);
		if (!values[1])
			continue ;
		printf("WORK_MICRO v1 counter=%d calls=%llu samples=%llu"
			" ticks=%llu clock_ticks_per_second=1000000000"
			" sampled_volume=%llu\n",
			i, values[0], values[1], values[2], values[3]);
	}
}
# else

static void	print_work_micro(const t_work_state *work)
{
	(void)work;
}
# endif

void	print_work_counters(const t_work_state *work,
			unsigned long long solutions, unsigned long long nodes)
{
	int	i;

	printf("WORK_COUNTERS v4 solutions=%llu nodes=%llu", solutions, nodes);
	i = 0;
	while (i < WORK_COUNT)
	{
		printf(" %s=%llu", work_counter_name(i), work_get(work, i));
		i++;
	}
	printf("\n");
	print_work_micro(work);
	fflush(stdout);
}
#else

void	print_work_counters(const t_work_state *work,
			unsigned long long solutions, unsigned long long nodes)
{
	(void)work;
	(void)solutions;
	(void)nodes;
}
#endif
