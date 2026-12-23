/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_timeout.h                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/12/10 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SEARCH_TIMEOUT_H
# define SEARCH_TIMEOUT_H
# include "types.h"
# include "search_stop.h"
# include "search_timeout_work.h"

/*
** Per-solve search budgets. Zero disables a budget. Several may be active
** together; the first to expire stops the search at the existing main-node
** checkpoint. cpu_seconds uses the budget CPU clock and work_seconds the
** calibrated work model, so work_seconds needs a model (search_timeout_work.h).
*/
typedef struct s_search_budget
{
	t_node_count	main_nodes;
	double			cpu_seconds;
	double			work_seconds;
}	t_search_budget;

/*
** Last reading of the CPU clock and the wall clock at that moment, from
** which the start of a budget is derived without a system call. set is 0 when
** there is none, as at the start of a batch: only one thread may use it.
*/
typedef struct s_cpu_anchor
{
	double	cpu;
	double	wall;
	int		set;
}	t_cpu_anchor;

/*
** A solver instance's budget and the state of its current solve, owned by
** the instance (t_solver_state.timeout). All zero, as after
** reset_instance_state, means no budget: the search runs until it ends or
** a stop is requested. A caller sets a budget between solves, from any
** source it likes (the CLI reads its environment, the native ABI a
** sky_budget per row). cancelled records an external stop and tripped a
** budget expiry, so callers can tell the two apart.
*/
typedef struct s_search_timeout
{
	t_search_budget		budget;
	t_cpu_anchor		anchor;
	double				cpu_deadline;
	double				wall_deadline;
	t_node_count		last;
	int					active;
	int					tripped;
	int					cancelled;
	int					error;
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
int		search_timeout_cancelled(const t_search_timeout *timeout);
int		search_timeout_expired(const t_search_timeout *timeout);
int		search_timeout_tripped(const t_search_timeout *timeout);
int		search_timeout_failed(const t_search_timeout *timeout);
double	search_timeout_cpu_seconds(void);
int		search_timeout_cpu_nanoseconds(unsigned long long *ns);

#endif
