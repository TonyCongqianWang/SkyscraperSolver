/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   params_depth_schedules.c                           :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/06 16:44:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/06 16:44:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include <stddef.h>
#include "params_depth_arrays.h"

/*
** Each schedule names its output table in t_depth_tables and the offsets
** of its five knot parameters in t_solver_params (params_depth_arrays.h).
*/
static const t_depth_schedule	g_int_schedules[] = {
{offsetof(t_depth_tables, prune_min_entropy[PRUNE_CONSTR]),
{offsetof(t_solver_params, prune_min_entropy_constr_p00),
	offsetof(t_solver_params, prune_min_entropy_constr_p1_64),
	offsetof(t_solver_params, prune_min_entropy_constr_p25),
	offsetof(t_solver_params, prune_min_entropy_constr_p50),
	offsetof(t_solver_params, prune_min_entropy_constr_p100)}},
{offsetof(t_depth_tables, prune_min_entropy[PRUNE_D1]),
{offsetof(t_solver_params, prune_min_entropy_d1_p00),
	offsetof(t_solver_params, prune_min_entropy_d1_p1_64),
	offsetof(t_solver_params, prune_min_entropy_d1_p25),
	offsetof(t_solver_params, prune_min_entropy_d1_p50),
	offsetof(t_solver_params, prune_min_entropy_d1_p100)}},
{offsetof(t_depth_tables, lookahead_continue_min_entropy),
{offsetof(t_solver_params, lookahead_continue_min_entropy_p00),
	offsetof(t_solver_params, lookahead_continue_min_entropy_p1_64),
	offsetof(t_solver_params, lookahead_continue_min_entropy_p25),
	offsetof(t_solver_params, lookahead_continue_min_entropy_p50),
	offsetof(t_solver_params, lookahead_continue_min_entropy_p100)}},
{offsetof(t_depth_tables, lookahead_constr_global_min_entropy),
{offsetof(t_solver_params, lookahead_constr_global_min_entropy_p00),
	offsetof(t_solver_params, lookahead_constr_global_min_entropy_p1_64),
	offsetof(t_solver_params, lookahead_constr_global_min_entropy_p25),
	offsetof(t_solver_params, lookahead_constr_global_min_entropy_p50),
	offsetof(t_solver_params, lookahead_constr_global_min_entropy_p100)}},
{offsetof(t_depth_tables, main_continue_min_entropy),
{offsetof(t_solver_params, main_continue_min_entropy_p00),
	offsetof(t_solver_params, main_continue_min_entropy_p1_64),
	offsetof(t_solver_params, main_continue_min_entropy_p25),
	offsetof(t_solver_params, main_continue_min_entropy_p50),
	offsetof(t_solver_params, main_continue_min_entropy_p100)}},
{offsetof(t_depth_tables, main_constr_global_min_entropy),
{offsetof(t_solver_params, main_constr_global_min_entropy_p00),
	offsetof(t_solver_params, main_constr_global_min_entropy_p1_64),
	offsetof(t_solver_params, main_constr_global_min_entropy_p25),
	offsetof(t_solver_params, main_constr_global_min_entropy_p50),
	offsetof(t_solver_params, main_constr_global_min_entropy_p100)}}
};

static const t_depth_schedule	g_double_schedules[] = {
{offsetof(t_depth_tables, lookahead_continue_slope),
{offsetof(t_solver_params, lookahead_continue_slope_p00),
	offsetof(t_solver_params, lookahead_continue_slope_p1_64),
	offsetof(t_solver_params, lookahead_continue_slope_p25),
	offsetof(t_solver_params, lookahead_continue_slope_p50),
	offsetof(t_solver_params, lookahead_continue_slope_p100)}},
{offsetof(t_depth_tables, period_coef_scale),
{offsetof(t_solver_params, period_coef_scale_p00),
	offsetof(t_solver_params, period_coef_scale_p1_64),
	offsetof(t_solver_params, period_coef_scale_p25),
	offsetof(t_solver_params, period_coef_scale_p50),
	offsetof(t_solver_params, period_coef_scale_p100)}},
{offsetof(t_depth_tables, period_coef_unset),
{offsetof(t_solver_params, period_coef_unset_p00),
	offsetof(t_solver_params, period_coef_unset_p1_64),
	offsetof(t_solver_params, period_coef_unset_p25),
	offsetof(t_solver_params, period_coef_unset_p50),
	offsetof(t_solver_params, period_coef_unset_p100)}},
{offsetof(t_depth_tables, constr_local_min_entropy),
{offsetof(t_solver_params, constr_local_min_entropy_p00),
	offsetof(t_solver_params, constr_local_min_entropy_p1_64),
	offsetof(t_solver_params, constr_local_min_entropy_p25),
	offsetof(t_solver_params, constr_local_min_entropy_p50),
	offsetof(t_solver_params, constr_local_min_entropy_p100)}},
{offsetof(t_depth_tables, constr_local_max_entropy),
{offsetof(t_solver_params, constr_local_max_entropy_p00),
	offsetof(t_solver_params, constr_local_max_entropy_p1_64),
	offsetof(t_solver_params, constr_local_max_entropy_p25),
	offsetof(t_solver_params, constr_local_max_entropy_p50),
	offsetof(t_solver_params, constr_local_max_entropy_p100)}},
{offsetof(t_depth_tables, lookahead_constr_local_min_entropy),
{offsetof(t_solver_params, lookahead_constr_local_min_entropy_p00),
	offsetof(t_solver_params, lookahead_constr_local_min_entropy_p1_64),
	offsetof(t_solver_params, lookahead_constr_local_min_entropy_p25),
	offsetof(t_solver_params, lookahead_constr_local_min_entropy_p50),
	offsetof(t_solver_params, lookahead_constr_local_min_entropy_p100)}},
{offsetof(t_depth_tables, lookahead_constr_local_max_entropy),
{offsetof(t_solver_params, lookahead_constr_local_max_entropy_p00),
	offsetof(t_solver_params, lookahead_constr_local_max_entropy_p1_64),
	offsetof(t_solver_params, lookahead_constr_local_max_entropy_p25),
	offsetof(t_solver_params, lookahead_constr_local_max_entropy_p50),
	offsetof(t_solver_params, lookahead_constr_local_max_entropy_p100)}},
{offsetof(t_depth_tables, main_continue_slope),
{offsetof(t_solver_params, main_continue_slope_p00),
	offsetof(t_solver_params, main_continue_slope_p1_64),
	offsetof(t_solver_params, main_continue_slope_p25),
	offsetof(t_solver_params, main_continue_slope_p50),
	offsetof(t_solver_params, main_continue_slope_p100)}},
{offsetof(t_depth_tables, main_constr_local_min_entropy),
{offsetof(t_solver_params, main_constr_local_min_entropy_p00),
	offsetof(t_solver_params, main_constr_local_min_entropy_p1_64),
	offsetof(t_solver_params, main_constr_local_min_entropy_p25),
	offsetof(t_solver_params, main_constr_local_min_entropy_p50),
	offsetof(t_solver_params, main_constr_local_min_entropy_p100)}},
{offsetof(t_depth_tables, main_constr_local_max_entropy),
{offsetof(t_solver_params, main_constr_local_max_entropy_p00),
	offsetof(t_solver_params, main_constr_local_max_entropy_p1_64),
	offsetof(t_solver_params, main_constr_local_max_entropy_p25),
	offsetof(t_solver_params, main_constr_local_max_entropy_p50),
	offsetof(t_solver_params, main_constr_local_max_entropy_p100)}},
{offsetof(t_depth_tables, la_period_coef_scale),
{offsetof(t_solver_params, la_period_coef_scale_p00),
	offsetof(t_solver_params, la_period_coef_scale_p1_64),
	offsetof(t_solver_params, la_period_coef_scale_p25),
	offsetof(t_solver_params, la_period_coef_scale_p50),
	offsetof(t_solver_params, la_period_coef_scale_p100)}},
{offsetof(t_depth_tables, la_period_coef_unset),
{offsetof(t_solver_params, la_period_coef_unset_p00),
	offsetof(t_solver_params, la_period_coef_unset_p1_64),
	offsetof(t_solver_params, la_period_coef_unset_p25),
	offsetof(t_solver_params, la_period_coef_unset_p50),
	offsetof(t_solver_params, la_period_coef_unset_p100)}}
};

static double	knot_value_int(const t_depth_schedule *schedule,
					const t_solver_params *params, const double *w)
{
	const char	*p;
	double		val;
	int			k;

	p = (const char *)params;
	val = 0.0;
	k = -1;
	while (++k < SCHEDULE_KNOT_COUNT)
		val += w[k] * *(const int *)(p + schedule->knots[k]);
	if (val < 0.0)
		val = 0.0;
	return (val);
}

static double	knot_value_double(const t_depth_schedule *schedule,
					const t_solver_params *params, const double *w)
{
	const char	*p;
	double		val;
	int			k;

	p = (const char *)params;
	val = 0.0;
	k = -1;
	while (++k < SCHEDULE_KNOT_COUNT)
		val += w[k] * *(const double *)(p + schedule->knots[k]);
	if (val < 0.0)
		val = 0.0;
	return (val);
}

/*
** Clamps every interpolated schedule at zero; integer schedules, which are
** entropy thresholds, are scaled by the size's multiplier and round to the
** nearest entropy unit. The tables are sized by their entries, so no count
** can disagree with them.
*/
void	init_depth_schedules_at(const t_solver_params *p, t_depth_tables *t,
			int d, const double *w)
{
	const t_depth_schedule	*s;
	size_t					i;

	i = 0;
	while (i < sizeof(g_int_schedules) / sizeof(*g_int_schedules))
	{
		s = &g_int_schedules[i++];
		((int *)((char *)t + s->table))[d]
			= schedule_int(knot_value_int(s, p, w) * t->min_entropy_scale
				+ 0.5);
	}
	i = 0;
	while (i < sizeof(g_double_schedules) / sizeof(*g_double_schedules))
	{
		s = &g_double_schedules[i++];
		((double *)((char *)t + s->table))[d] = knot_value_double(s, p, w);
	}
}
