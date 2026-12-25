/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_timeout.c                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/11/28 13:37:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "search_timeout.h"

void	search_timeout_set_budget(t_search_timeout *timeout,
			const t_search_budget *budget)
{
	timeout->budget = *budget;
	timeout->active = budget->main_nodes || budget->work_seconds > 0;
}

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
}

int	search_timeout_check(t_search_timeout *timeout, t_node_count main_nodes,
		const t_search_stop *stop)
{
	if (search_stop_requested(stop))
		timeout->cancelled = 1;
	if (timeout->cancelled || timeout->tripped)
		return (1);
	if (!timeout->active || main_nodes == timeout->last)
		return (0);
	timeout->last = main_nodes;
	timeout->tripped = (timeout->budget.main_nodes
			&& main_nodes >= timeout->budget.main_nodes)
		|| search_timeout_expired(timeout);
	return (timeout->tripped);
}

/*
** Whether a budget stopped the search. A work budget also counts when the
** finished search used it up after the last checkpoint.
*/
int	search_timeout_expired(const t_search_timeout *timeout)
{
	return (timeout->tripped
		|| (timeout->budget.work_seconds > 0
			&& work_model_seconds(timeout->work_model, timeout->work)
			>= timeout->budget.work_seconds));
}

int	search_timeout_stopped(const t_search_timeout *timeout)
{
	return (timeout->cancelled || search_timeout_expired(timeout));
}
