/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   params_math_getters.c                              :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/30 17:35:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/30 17:35:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "params_math.h"

double	get_weight_cell_constr_ratio(int size)
{
	const t_solver_params	*p;

	p = solver_params();
	if (size <= 7)
		return (p->weight_cell_constr_ratio_le7);
	if (size == 8)
		return (p->weight_cell_constr_ratio_s8);
	return (p->weight_cell_constr_ratio_s9);
}

double	get_weight_total_scale(int size)
{
	const t_solver_params	*p;

	p = solver_params();
	if (size <= 7)
		return (p->weight_total_scale_le7);
	if (size == 8)
		return (p->weight_total_scale_s8);
	return (p->weight_total_scale_s9);
}
