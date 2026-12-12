/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   params_size_poly.c                                 :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/12 20:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/12 20:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "params_math.h"

/*
** le7 quantities are quadratics in the board size, centred at 7 so that the
** constant term is the value at size 7 and the default (0, 0) slope terms
** keep it for every size.
*/
static double	le7_poly(int size, double c0, double c1, double c2)
{
	double	x;

	x = (double)(size - 7);
	return (c0 + c1 * x + c2 * x * x);
}

/* The le7 polynomial is clamped to the registry range of the scale. */
double	get_weight_total_scale(const t_solver_params *p, int size)
{
	double	value;

	if (size == 8)
		return (p->weight_total_scale_s8);
	if (size > 8)
		return (p->weight_total_scale_s9);
	value = le7_poly(size, p->weight_total_scale_le7,
			p->weight_total_scale_lin_le7, p->weight_total_scale_quad_le7);
	if (value < WEIGHT_TOTAL_SCALE_MIN)
		return (WEIGHT_TOTAL_SCALE_MIN);
	if (value > WEIGHT_TOTAL_SCALE_MAX)
		return (WEIGHT_TOTAL_SCALE_MAX);
	return (value);
}

/*
** Multiplier of the entropy-unit thresholds of a board size. Size 9 is the
** reference of the shared thresholds; the le7 polynomial is kept positive.
*/
double	get_min_entropy_scale(const t_solver_params *p, int size)
{
	double	value;

	if (size == 8)
		return (p->min_entropy_scale_s8);
	if (size > 8)
		return (1.0);
	value = le7_poly(size, p->min_entropy_scale_le7,
			p->min_entropy_scale_lin_le7, p->min_entropy_scale_quad_le7);
	if (value < MIN_ENTROPY_SCALE_FLOOR)
		return (MIN_ENTROPY_SCALE_FLOOR);
	return (value);
}
