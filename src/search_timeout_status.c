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

#include "search_timeout_state.h"
#include "search_timeout_backend.h"

void	search_timeout_set_budget(const t_search_budget *budget)
{
	g_search_timeout.budget = *budget;
	g_search_timeout.active = budget->main_nodes || budget->cpu_seconds > 0
		|| budget->work_seconds > 0;
}

/*
** A work budget also counts as expired when the finished search used it
** up after the last checkpoint, matching the CLI's work-model status.
*/
int	search_timeout_expired(void)
{
	return (g_search_timeout.tripped
		|| (g_search_timeout.budget.work_seconds > 0
			&& search_timeout_work_now()
			>= g_search_timeout.budget.work_seconds));
}

int	search_timeout_cancelled(void)
{
	return (g_search_timeout.cancelled);
}

int	search_timeout_stopped(void)
{
	return (g_search_timeout.cancelled || search_timeout_expired());
}

int	search_timeout_failed(void)
{
	return (g_search_timeout.error);
}
