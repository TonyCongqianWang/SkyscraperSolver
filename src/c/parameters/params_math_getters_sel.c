/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   params_math_getters_sel.c                          :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/10/17 14:12:00 by towang            #+#    #+#             */
/*   Updated: 2026/10/17 14:12:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "params_math.h"

double	get_sel_weight_cell_constr_ratio(int size)
{
	const t_solver_params	*p;

	p = solver_params();
	if (size <= 7)
		return (p->sel_weight_cell_constr_ratio_le7);
	if (size == 8)
		return (p->sel_weight_cell_constr_ratio_s8);
	return (p->sel_weight_cell_constr_ratio_s9);
}

double	get_sel_power_cell(int size)
{
	const t_solver_params	*p;
	double					u;

	p = solver_params();
	if (size <= 7)
		u = p->sel_power_cell_le7;
	else if (size == 8)
		u = p->sel_power_cell_s8;
	else
		u = p->sel_power_cell_s9;
	return (u * u * u);
}

double	get_sel_power_constr(int size)
{
	const t_solver_params	*p;
	double					u;

	p = solver_params();
	if (size <= 7)
		u = p->sel_power_constr_le7;
	else if (size == 8)
		u = p->sel_power_constr_s8;
	else
		u = p->sel_power_constr_s9;
	return (u * u * u);
}
