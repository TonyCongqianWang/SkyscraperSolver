/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   params_depth_arrays.c                              :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/09/03 14:30:00 by towang            #+#    #+#             */
/*   Updated: 2026/09/03 14:30:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "params_depth_arrays.h"
#include "params_math.h"

int		g_depth_prune_min_entropy[PRUNE_METHOD_COUNT][DEPTH_ARRAY_SIZE];
int		g_depth_lookahead_continue_min_entropy[DEPTH_ARRAY_SIZE];
int		g_depth_lookahead_constr_global_min_entropy[DEPTH_ARRAY_SIZE];
int		g_depth_main_continue_min_entropy[DEPTH_ARRAY_SIZE];
int		g_depth_main_constr_global_min_entropy[DEPTH_ARRAY_SIZE];

double	g_depth_lookahead_continue_slope[DEPTH_ARRAY_SIZE];
double	g_depth_period_coef_scale[DEPTH_ARRAY_SIZE];
double	g_depth_period_coef_unset[DEPTH_ARRAY_SIZE];
double	g_depth_constr_local_min_entropy[DEPTH_ARRAY_SIZE];
double	g_depth_constr_local_max_entropy[DEPTH_ARRAY_SIZE];
double	g_depth_lookahead_constr_local_min_entropy[DEPTH_ARRAY_SIZE];
double	g_depth_lookahead_constr_local_max_entropy[DEPTH_ARRAY_SIZE];
double	g_depth_main_continue_slope[DEPTH_ARRAY_SIZE];
double	g_depth_main_constr_local_min_entropy[DEPTH_ARRAY_SIZE];
double	g_depth_main_constr_local_max_entropy[DEPTH_ARRAY_SIZE];

int		g_depth_arrays_size;

void	init_depth_arrays(int size, int squared_size)
{
	int		b;
	int		d;
	int		assigned;
	double	w[SCHEDULE_KNOT_COUNT];

	d = -1;
	while (++d <= squared_size)
	{
		assigned = -1;
		while (++assigned <= squared_size)
		{
			b = d * DEPTH_STRIDE + assigned;
			compute_catmull_weights(effective_depth(size, d,
					squared_size - assigned, 0), w);
			init_depth_schedules_at(b, w);
		}
	}
	g_depth_arrays_size = size;
}

/*
** Columns count solver assignments, so one table serves every given count
** at the same board size.
*/
void	invalidate_depth_arrays(void)
{
	g_depth_arrays_size = 0;
}

void	ensure_depth_arrays(int size, int squared_size)
{
	if (g_depth_arrays_size != size)
		init_depth_arrays(size, squared_size);
}
