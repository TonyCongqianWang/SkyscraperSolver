/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   params_math_getters_drop.c                         :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/10/17 14:12:00 by towang            #+#    #+#             */
/*   Updated: 2026/10/17 14:12:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "params_math.h"

double	get_sel_drop_pos_weight(const t_solver_params *p, int size)
{
	if (size <= 7)
		return (p->sel_drop_pos_weight_le7);
	if (size == 8)
		return (p->sel_drop_pos_weight_s8);
	return (p->sel_drop_pos_weight_s9);
}

double	get_sel_drop_neg_weight(const t_solver_params *p, int size)
{
	if (size <= 7)
		return (p->sel_drop_neg_weight_le7);
	if (size == 8)
		return (p->sel_drop_neg_weight_s8);
	return (p->sel_drop_neg_weight_s9);
}

double	get_sel_drop_prod_weight(const t_solver_params *p, int size)
{
	if (size <= 7)
		return (p->sel_drop_prod_weight_le7);
	if (size == 8)
		return (p->sel_drop_prod_weight_s8);
	return (p->sel_drop_prod_weight_s9);
}

double	get_sel_drop_tie_window(const t_solver_params *p, int size)
{
	if (size <= 7)
		return (p->sel_drop_tie_window_le7);
	if (size == 8)
		return (p->sel_drop_tie_window_s8);
	return (p->sel_drop_tie_window_s9);
}

double	get_sel_tie_value_weight(const t_solver_params *p, int size)
{
	if (size <= 7)
		return (p->sel_tie_value_weight_le7);
	if (size == 8)
		return (p->sel_tie_value_weight_s8);
	return (p->sel_tie_value_weight_s9);
}
