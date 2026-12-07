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

#include "params_period_matrix.h"
#include "params_double.h"

/*
** Row: the method waiting to run; column: the method whose last run on the
** line it waits for. The diagonal is each method's own period multiplier;
** cross terms let a method wait after another one covered the line.
*/
static double *const	g_period_matrix[PRUNE_METHOD_COUNT][PRUNE_METHOD_COUNT]
	= {
{&g_period_matrix_constr_constr, &g_period_matrix_constr_d1,
	&g_period_matrix_constr_d3},
{&g_period_matrix_d1_constr, &g_period_matrix_d1_d1, &g_period_matrix_d1_d3},
{&g_period_matrix_d3_constr, &g_period_matrix_d3_d1, &g_period_matrix_d3_d3}
};

/*
** Negative values from env overrides act as 0: a negative wait would keep
** a method due forever after a run that pruned nothing.
*/
double	get_period_multiplier(int method, int since)
{
	if (*g_period_matrix[method][since] < 0)
		return (0);
	return (*g_period_matrix[method][since]);
}

double	get_sched_local_weight(void)
{
	if (g_sched_local_weight < 0)
		return (0);
	return (g_sched_local_weight);
}
