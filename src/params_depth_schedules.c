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
#include "params_int.h"
#include "params_double.h"

static const t_int_schedule		g_int_schedules[] = {
{g_depth_prune_min_entropy[PRUNE_CONSTR],
{&g_prune_min_entropy_constr_p00, &g_prune_min_entropy_constr_p1_64,
	&g_prune_min_entropy_constr_p25, &g_prune_min_entropy_constr_p50,
	&g_prune_min_entropy_constr_p100}},
{g_depth_prune_min_entropy[PRUNE_D1],
{&g_prune_min_entropy_d1_p00, &g_prune_min_entropy_d1_p1_64,
	&g_prune_min_entropy_d1_p25, &g_prune_min_entropy_d1_p50,
	&g_prune_min_entropy_d1_p100}},
{g_depth_prune_min_entropy[PRUNE_D3],
{&g_prune_min_entropy_d3_p00, &g_prune_min_entropy_d3_p1_64,
	&g_prune_min_entropy_d3_p25, &g_prune_min_entropy_d3_p50,
	&g_prune_min_entropy_d3_p100}},
{g_depth_lookahead_continue_min_entropy,
{&g_lookahead_continue_min_entropy_p00, &g_lookahead_continue_min_entropy_p1_64,
	&g_lookahead_continue_min_entropy_p25,
	&g_lookahead_continue_min_entropy_p50,
	&g_lookahead_continue_min_entropy_p100}},
{g_depth_lookahead_constr_global_min_entropy,
{&g_lookahead_constr_global_min_entropy_p00,
	&g_lookahead_constr_global_min_entropy_p1_64,
	&g_lookahead_constr_global_min_entropy_p25,
	&g_lookahead_constr_global_min_entropy_p50,
	&g_lookahead_constr_global_min_entropy_p100}},
{g_depth_main_continue_min_entropy,
{&g_main_continue_min_entropy_p00, &g_main_continue_min_entropy_p1_64,
	&g_main_continue_min_entropy_p25, &g_main_continue_min_entropy_p50,
	&g_main_continue_min_entropy_p100}},
{g_depth_main_constr_global_min_entropy,
{&g_main_constr_global_min_entropy_p00, &g_main_constr_global_min_entropy_p1_64,
	&g_main_constr_global_min_entropy_p25,
	&g_main_constr_global_min_entropy_p50,
	&g_main_constr_global_min_entropy_p100}}
};

static const t_double_schedule	g_double_schedules[] = {
{g_depth_lookahead_continue_slope,
{&g_lookahead_continue_slope_p00, &g_lookahead_continue_slope_p1_64,
	&g_lookahead_continue_slope_p25, &g_lookahead_continue_slope_p50,
	&g_lookahead_continue_slope_p100}},
{g_depth_period_coef_scale,
{&g_period_coef_scale_p00, &g_period_coef_scale_p1_64, &g_period_coef_scale_p25,
	&g_period_coef_scale_p50, &g_period_coef_scale_p100}},
{g_depth_period_coef_unset,
{&g_period_coef_unset_p00, &g_period_coef_unset_p1_64, &g_period_coef_unset_p25,
	&g_period_coef_unset_p50, &g_period_coef_unset_p100}},
{g_depth_constr_local_min_entropy,
{&g_constr_local_min_entropy_p00, &g_constr_local_min_entropy_p1_64,
	&g_constr_local_min_entropy_p25, &g_constr_local_min_entropy_p50,
	&g_constr_local_min_entropy_p100}},
{g_depth_constr_local_max_entropy,
{&g_constr_local_max_entropy_p00, &g_constr_local_max_entropy_p1_64,
	&g_constr_local_max_entropy_p25, &g_constr_local_max_entropy_p50,
	&g_constr_local_max_entropy_p100}},
{g_depth_lookahead_constr_local_min_entropy,
{&g_lookahead_constr_local_min_entropy_p00,
	&g_lookahead_constr_local_min_entropy_p1_64,
	&g_lookahead_constr_local_min_entropy_p25,
	&g_lookahead_constr_local_min_entropy_p50,
	&g_lookahead_constr_local_min_entropy_p100}},
{g_depth_lookahead_constr_local_max_entropy,
{&g_lookahead_constr_local_max_entropy_p00,
	&g_lookahead_constr_local_max_entropy_p1_64,
	&g_lookahead_constr_local_max_entropy_p25,
	&g_lookahead_constr_local_max_entropy_p50,
	&g_lookahead_constr_local_max_entropy_p100}},
{g_depth_main_continue_slope,
{&g_main_continue_slope_p00, &g_main_continue_slope_p1_64,
	&g_main_continue_slope_p25, &g_main_continue_slope_p50,
	&g_main_continue_slope_p100}},
{g_depth_main_constr_local_min_entropy,
{&g_main_constr_local_min_entropy_p00, &g_main_constr_local_min_entropy_p1_64,
	&g_main_constr_local_min_entropy_p25, &g_main_constr_local_min_entropy_p50,
	&g_main_constr_local_min_entropy_p100}},
{g_depth_main_constr_local_max_entropy,
{&g_main_constr_local_max_entropy_p00, &g_main_constr_local_max_entropy_p1_64,
	&g_main_constr_local_max_entropy_p25, &g_main_constr_local_max_entropy_p50,
	&g_main_constr_local_max_entropy_p100}}
};

static double	knot_value_int(const t_int_schedule *schedule, const double *w)
{
	double	val;
	int		k;

	val = 0.0;
	k = -1;
	while (++k < SCHEDULE_KNOT_COUNT)
		val += w[k] * *schedule->knots[k];
	if (val < 0.0)
		val = 0.0;
	return (val);
}

static double	knot_value_double(const t_double_schedule *schedule,
					const double *w)
{
	double	val;
	int		k;

	val = 0.0;
	k = -1;
	while (++k < SCHEDULE_KNOT_COUNT)
		val += w[k] * *schedule->knots[k];
	if (val < 0.0)
		val = 0.0;
	return (val);
}

/*
** Clamps every interpolated schedule at zero; integer schedules round to
** the nearest entropy unit. The tables are sized by their entries, so no
** count can disagree with them.
*/
void	init_depth_schedules_at(int d, const double *w)
{
	size_t	i;

	i = 0;
	while (i < sizeof(g_int_schedules) / sizeof(*g_int_schedules))
	{
		g_int_schedules[i].depth[d]
			= schedule_int(knot_value_int(&g_int_schedules[i], w) + 0.5);
		i++;
	}
	i = 0;
	while (i < sizeof(g_double_schedules) / sizeof(*g_double_schedules))
	{
		g_double_schedules[i].depth[d]
			= knot_value_double(&g_double_schedules[i], w);
		i++;
	}
}
