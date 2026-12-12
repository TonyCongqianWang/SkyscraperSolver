/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_timeout_status.c                            :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/10 18:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/10 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "search_timeout.h"
#include "search_timeout_backend.h"

void	search_timeout_set_budget(t_search_timeout *timeout,
			const t_search_budget *budget)
{
	timeout->budget = *budget;
	timeout->active = budget->main_nodes || budget->cpu_seconds > 0
		|| budget->work_seconds > 0;
}

/*
** A work budget also counts as expired when the finished search used it
** up after the last checkpoint, matching the CLI's work-model status.
*/
int	search_timeout_expired(const t_search_timeout *timeout)
{
	return (timeout->tripped
		|| (timeout->budget.work_seconds > 0
			&& search_timeout_work_now(timeout)
			>= timeout->budget.work_seconds));
}

int	search_timeout_cancelled(const t_search_timeout *timeout)
{
	return (timeout->cancelled);
}

int	search_timeout_stopped(const t_search_timeout *timeout)
{
	return (timeout->cancelled || search_timeout_expired(timeout));
}

int	search_timeout_failed(const t_search_timeout *timeout)
{
	return (timeout->error);
}
