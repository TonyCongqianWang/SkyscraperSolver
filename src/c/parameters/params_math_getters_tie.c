/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   params_math_getters_tie.c                          :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/10/17 14:12:00 by towang            #+#    #+#             */
/*   Updated: 2026/10/17 14:12:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "params_math.h"

double	get_sel_tie_same_value(const t_solver_params *p, int size)
{
	if (size <= 7)
		return (p->sel_tie_same_value_le7);
	if (size == 8)
		return (p->sel_tie_same_value_s8);
	return (p->sel_tie_same_value_s9);
}
