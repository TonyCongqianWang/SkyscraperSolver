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
