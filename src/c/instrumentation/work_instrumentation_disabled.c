/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   work_instrumentation_disabled.c                    :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:51:38 by towang            #+#    #+#             */
/*   Updated: 2025/01/31 00:38:53 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"

#ifndef WORK_INSTRUMENTED

void	work_dp_init(t_work_state *work, int size)
{
	(void)work;
	(void)size;
}

void	work_reset(t_work_state *work)
{
	(void)work;
}

void	work_add(t_work_state *work, t_work_counter counter,
			unsigned long long amount)
{
	(void)work;
	(void)counter;
	(void)amount;
}

unsigned long long	work_get(const t_work_state *work, t_work_counter counter)
{
	(void)work;
	(void)counter;
	return (0);
}

void	work_sort_shift(t_work_state *work, t_work_counter compare,
			t_work_counter shift)
{
	(void)work;
	(void)compare;
	(void)shift;
}

#endif
