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

#include "search_timeout.h"
#include "search_timeout_backend.h"

/*
** Starts a solve: clears the run state and keeps the budget. Work budgets
** read the instance's counters and model through the pointers given here.
*/
void	search_timeout_init(t_search_timeout *timeout, const t_work_state *work,
			const t_work_model *work_model)
{
	timeout->work = work;
	timeout->work_model = work_model;
	timeout->last = 0;
	timeout->tripped = 0;
	timeout->cancelled = 0;
	timeout->error = 0;
	search_timeout_cpu_start(timeout);
}

static int	budget_expired(t_search_timeout *timeout, t_node_count main_nodes)
{
	const t_search_budget	*budget;

	budget = &timeout->budget;
	if (budget->main_nodes && main_nodes >= budget->main_nodes)
		return (1);
	if (budget->cpu_seconds > 0 && search_timeout_cpu_expired(timeout))
		return (1);
	return (budget->work_seconds > 0
		&& search_timeout_clock_expired(timeout,
			search_timeout_work_now(timeout), budget->work_seconds));
}

int	search_timeout_check(t_search_timeout *timeout, t_node_count main_nodes,
		const t_search_stop *stop)
{
	if (search_stop_requested(stop))
		timeout->cancelled = 1;
	if (timeout->cancelled || timeout->tripped || timeout->error)
		return (1);
	if (!timeout->active || main_nodes == timeout->last)
		return (0);
	timeout->last = main_nodes;
	timeout->tripped = budget_expired(timeout, main_nodes);
	return (timeout->tripped || timeout->error);
}

/* A budget stopped the search at a checkpoint (not the final work check). */
int	search_timeout_tripped(const t_search_timeout *timeout)
{
	return (timeout->tripped);
}
