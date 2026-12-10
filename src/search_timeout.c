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
#include "search_timeout_backend.h"
#include <float.h>

static double		g_seconds;
static double		g_deadline;
static t_node_count	g_limit;
static t_node_count	g_last;
static int			g_stopped;
static int			g_error;

void	search_timeout_configure(double seconds, t_node_count limit)
{
	g_seconds = seconds;
	g_limit = limit;
}

void	search_timeout_init(void)
{
	double	now;

	g_deadline = 0;
	g_last = 0;
	g_stopped = 0;
	g_error = 0;
	if (g_seconds > 0)
	{
		now = search_timeout_backend_origin();
		if (!(now >= 0 && now + g_seconds <= DBL_MAX))
			g_error = 1;
		else
			g_deadline = now + g_seconds;
	}
}

int	search_timeout_check(t_node_count main_nodes, const t_search_stop *stop)
{
	double	now;

	if (search_stop_requested(stop))
		g_stopped = 1;
	if (g_stopped || g_error)
		return (1);
	if ((!g_seconds && !g_limit) || main_nodes == g_last)
		return (0);
	g_last = main_nodes;
	if (g_seconds > 0)
	{
		now = search_timeout_backend_now();
		if (!(now >= 0 && now <= DBL_MAX))
			g_error = 1;
		else
			g_stopped = (now >= g_deadline);
	}
	else
		g_stopped = (main_nodes >= g_limit);
	return (g_stopped || g_error);
}

int	search_timeout_stopped(void)
{
	return (g_stopped || (g_seconds > 0
			&& search_timeout_backend_final(g_deadline)));
}

int	search_timeout_failed(void)
{
	return (g_error);
}
