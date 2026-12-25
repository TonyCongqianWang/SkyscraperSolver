/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_timeout.h                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/11/28 13:37:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SEARCH_TIMEOUT_H
# define SEARCH_TIMEOUT_H
# include "types.h"
# include "search_stop.h"
# include "work_model.h"

/*
** Per-solve search limits. Zero disables one. Both are deterministic, and the
** first to expire stops the search at the existing main-node checkpoint.
** work_seconds is time predicted by the work model (work_model.h), so it needs
** instrumented counters. The solver itself has no limit in real time: a
** caller that wants one requests a stop (search_stop.h).
*/
typedef struct s_search_budget
{
	t_node_count	main_nodes;
	double			work_seconds;
}	t_search_budget;

/*
** A solver instance's budget and the state of its current solve, owned by
** the instance (t_solver_state.timeout). All zero, as after
** reset_instance_state, means no budget: the search runs until it ends or
** a stop is requested. cancelled records an external stop and tripped a
** budget expiry, so callers can tell the two apart.
*/
typedef struct s_search_timeout
{
	t_search_budget		budget;
	t_node_count		last;
	int					active;
	int					tripped;
	int					cancelled;
	const t_work_state	*work;
	const t_work_model	*work_model;
}	t_search_timeout;

void	search_timeout_set_budget(t_search_timeout *timeout,
			const t_search_budget *budget);
void	search_timeout_init(t_search_timeout *timeout, const t_work_state *work,
			const t_work_model *work_model);
int		search_timeout_check(t_search_timeout *timeout,
			t_node_count main_nodes, const t_search_stop *stop);
int		search_timeout_stopped(const t_search_timeout *timeout);
int		search_timeout_expired(const t_search_timeout *timeout);

#endif
