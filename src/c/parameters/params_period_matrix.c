/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   params_period_matrix.c                             :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/06 16:44:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/06 16:44:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include <stddef.h>
#include "params_period_matrix.h"
#include "params_struct.h"

/*
** Row: the method waiting to run; column: the method whose last run on the
** line it waits for. The diagonal is each method's own period multiplier;
** cross terms let a method wait after another one covered the line. Each
** entry is the offset of its member in t_solver_params.
*/
static const size_t	g_period_matrix[][PRUNE_METHOD_COUNT] = {
{offsetof(t_solver_params, period_matrix_constr_constr),
	offsetof(t_solver_params, period_matrix_constr_d1),
	offsetof(t_solver_params, period_matrix_constr_d3)},
{offsetof(t_solver_params, period_matrix_d1_constr),
	offsetof(t_solver_params, period_matrix_d1_d1),
	offsetof(t_solver_params, period_matrix_d1_d3)},
{offsetof(t_solver_params, period_matrix_d3_constr),
	offsetof(t_solver_params, period_matrix_d3_d1),
	offsetof(t_solver_params, period_matrix_d3_d3)}
};

/*
** Per method, the steps P1 and P2 of its priority levels: level 1 waits
** (1 + P1) times the level-0 wait, level 2 (1 + P1 + P2) times.
*/
static const size_t	g_priority_steps[][2] = {
{offsetof(t_solver_params, prune_priority_p1_constr),
	offsetof(t_solver_params, prune_priority_p2_constr)},
{offsetof(t_solver_params, prune_priority_p1_d1),
	offsetof(t_solver_params, prune_priority_p2_d1)},
{offsetof(t_solver_params, prune_priority_p1_d3),
	offsetof(t_solver_params, prune_priority_p2_d3)}
};

/*
** Negative values act as 0: a negative wait would keep a method due
** forever after a run that pruned nothing.
*/
double	get_period_multiplier(const t_solver_params *p, int method, int since)
{
	double	value;

	value = *(const double *)((const char *)p
			+ g_period_matrix[method][since]);
	if (value < 0)
		return (0);
	return (value);
}

double	get_sched_local_weight(const t_solver_params *p)
{
	double	value;

	value = p->sched_local_weight;
	if (value < 0)
		return (0);
	return (value);
}

static double	nonnegative(double value)
{
	if (value < 0)
		return (0);
	return (value);
}

/* Factor of the level-0 wait at a priority level; negative steps act as 0. */
double	get_priority_factor(const t_solver_params *p, int method, int level)
{
	const char	*base;
	double		factor;
	int			step;

	base = (const char *)p;
	factor = 1.0;
	step = -1;
	while (++step < level)
		factor += nonnegative(*(const double *)(base
					+ g_priority_steps[method][step]));
	return (factor);
}

/*
** Weight of the global (local == 0) or the line entropy drop at a priority
** level. Level 0 is the scheduler potential: global weight 1 and
** SCHED_LOCAL_WEIGHT; levels 1 and 2 have their own, negative values act as 0.
*/
double	get_sched_level_weight(const t_solver_params *p, int level, int local)
{
	if (level == 0 && local)
		return (get_sched_local_weight(p));
	if (level == 0)
		return (1.0);
	if (level == 1 && local)
		return (nonnegative(p->sched_local_weight_l1));
	if (level == 1)
		return (nonnegative(p->sched_total_weight_l1));
	if (local)
		return (nonnegative(p->sched_local_weight_l2));
	return (nonnegative(p->sched_total_weight_l2));
}
