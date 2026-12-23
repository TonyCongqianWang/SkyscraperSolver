/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_timeout_cpu.c                               :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/12/10 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "search_timeout_backend.h"
#include <float.h>

/* Whether a budget clock reached its deadline; notes a clock that failed. */
int	search_timeout_clock_expired(t_search_timeout *timeout, double now,
		double deadline)
{
	if (!(now >= 0 && now <= DBL_MAX))
	{
		timeout->error = 1;
		return (0);
	}
	return (now >= deadline);
}

/*
** The CPU time at the wall time given. A thread uses at most as much CPU time
** as passes on the wall clock, so an anchor no older than slack gives it to
** within slack, and never too low. Otherwise the clock is read, which is a
** system call.
*/
static double	cpu_time_at(t_cpu_anchor *anchor, double wall, double slack)
{
	if (wall < 0 || !anchor->set || wall - anchor->wall > slack)
	{
		anchor->cpu = search_timeout_cpu_now();
		anchor->wall = wall;
		anchor->set = (wall >= 0 && anchor->cpu >= 0);
		return (anchor->cpu);
	}
	return (anchor->cpu + (wall - anchor->wall));
}

/*
** Starts the CPU budget, if there is one. It never ends early, and at most
** 0.1% late by the anchor.
*/
void	search_timeout_cpu_start(t_search_timeout *timeout)
{
	double	wall;
	double	now;

	timeout->cpu_deadline = 0;
	timeout->wall_deadline = 0;
	if (!(timeout->budget.cpu_seconds > 0))
		return ;
	wall = search_timeout_wall_now();
	now = cpu_time_at(&timeout->anchor, wall,
			timeout->budget.cpu_seconds / 1000);
	timeout->wall_deadline = wall + timeout->budget.cpu_seconds;
	if (!(now >= 0 && now + timeout->budget.cpu_seconds <= DBL_MAX))
		timeout->error = 1;
	else
		timeout->cpu_deadline = now + timeout->budget.cpu_seconds;
}

/*
** Runs at every main node, so it reads the wall clock first: the budget cannot
** be used up before the wall deadline. After it, the CPU time left moves the
** wall deadline.
*/
int	search_timeout_cpu_expired(t_search_timeout *timeout)
{
	double	wall;
	double	now;

	wall = search_timeout_wall_now();
	if (wall >= 0 && wall < timeout->wall_deadline)
		return (0);
	now = search_timeout_cpu_now();
	timeout->wall_deadline = wall + (timeout->cpu_deadline - now);
	return (search_timeout_clock_expired(timeout, now,
			timeout->cpu_deadline));
}
