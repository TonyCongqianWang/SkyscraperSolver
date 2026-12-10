/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_timeout.c                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/12/10 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "search_timeout_state.h"
#include "search_timeout_backend.h"
#include <float.h>

t_search_timeout_state	g_search_timeout;

void	search_timeout_init(void)
{
	t_search_timeout_state	*state;
	double					now;

	state = &g_search_timeout;
	state->cpu_deadline = 0;
	state->last = 0;
	state->tripped = 0;
	state->cancelled = 0;
	state->error = 0;
	if (state->budget.cpu_seconds > 0)
	{
		now = search_timeout_cpu_now();
		if (!(now >= 0 && now + state->budget.cpu_seconds <= DBL_MAX))
			state->error = 1;
		else
			state->cpu_deadline = now + state->budget.cpu_seconds;
	}
}

static int	clock_expired(double now, double deadline)
{
	if (!(now >= 0 && now <= DBL_MAX))
	{
		g_search_timeout.error = 1;
		return (0);
	}
	return (now >= deadline);
}

static int	budget_expired(t_node_count main_nodes)
{
	const t_search_budget	*budget;

	budget = &g_search_timeout.budget;
	if (budget->main_nodes && main_nodes >= budget->main_nodes)
		return (1);
	if (budget->cpu_seconds > 0
		&& clock_expired(search_timeout_cpu_now(),
			g_search_timeout.cpu_deadline))
		return (1);
	return (budget->work_seconds > 0
		&& clock_expired(search_timeout_work_now(), budget->work_seconds));
}

int	search_timeout_check(t_node_count main_nodes, const t_search_stop *stop)
{
	t_search_timeout_state	*state;

	state = &g_search_timeout;
	if (search_stop_requested(stop))
		state->cancelled = 1;
	if (state->cancelled || state->tripped || state->error)
		return (1);
	if (!state->active || main_nodes == state->last)
		return (0);
	state->last = main_nodes;
	state->tripped = budget_expired(main_nodes);
	return (state->tripped || state->error);
}

/* A budget stopped the search at a checkpoint (not the final work check). */
int	search_timeout_tripped(void)
{
	return (g_search_timeout.tripped);
}
