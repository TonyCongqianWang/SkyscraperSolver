/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   work_instrumentation_micro_enabled.c               :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/22 19:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/11/22 19:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"

#if defined(WORK_INSTRUMENTED) && defined(WORK_MICRO_TIMING)

static t_work_counter	work_micro_volume(t_work_counter counter)
{
	if (counter == WORK_CACHE_PAIR_COPY_CALL)
		return (WORK_CACHE_PAIR_COPY);
	if (counter == WORK_LINE_SCORE)
		return (WORK_LINE_SCORE_VALUE);
	if (counter == WORK_INDEX_COPY_CALL)
		return (WORK_INDEX_COPY_PAIR);
	if (counter == WORK_CONSTRAINT_CHECK_CALL)
		return (WORK_CONSTRAINT_CHECK_CELL);
	return (WORK_COUNT);
}

void	work_micro_begin(t_work_state *work, t_work_counter counter)
{
	t_work_micro	*m;
	t_work_counter	volume;

	if (counter < 0 || counter >= WORK_COUNT)
		return ;
	m = &work->micro;
	m->calls[counter]++;
	if (m->calls[counter] % 64 != 0 || m->active[counter])
		return ;
	volume = work_micro_volume(counter);
	if (volume != WORK_COUNT)
		m->vol_starts[counter] = work_get(work, volume);
	m->starts[counter] = work_micro_now(work);
	m->active[counter] = 1;
}

void	work_micro_end(t_work_state *work, t_work_counter counter)
{
	t_work_micro		*m;
	unsigned long long	end;
	t_work_counter		volume;

	m = &work->micro;
	if (counter < 0 || counter >= WORK_COUNT || !m->active[counter])
		return ;
	end = work_micro_now(work);
	volume = work_micro_volume(counter);
	if (end >= m->starts[counter])
		m->ticks[counter] += end - m->starts[counter];
	if (volume != WORK_COUNT)
		m->volumes[counter] += work_get(work, volume) - m->vol_starts[counter];
	m->samples[counter]++;
	m->active[counter] = 0;
}

void	work_micro_reset(t_work_state *work)
{
	t_work_micro	*m;
	int				i;

	m = &work->micro;
	work_micro_reset_clock(work);
	i = -1;
	while (++i < WORK_COUNT)
	{
		m->calls[i] = 0;
		m->samples[i] = 0;
		m->ticks[i] = 0;
		m->volumes[i] = 0;
		m->active[i] = 0;
	}
}

void	work_micro_get(const t_work_state *work, t_work_counter counter,
			unsigned long long values[4])
{
	values[0] = work->micro.calls[counter];
	values[1] = work->micro.samples[counter];
	values[2] = work->micro.ticks[counter];
	values[3] = work->micro.volumes[counter];
}

#endif
