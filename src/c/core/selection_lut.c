/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   selection_lut.c                                    :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:42 by towang            #+#    #+#             */
/*   Updated: 2026/06/10 11:03:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "node_selection.h"
#include "math_utils.h"
#include "params_math.h"
#include "params_config.h"

/* Box-Cox transform of a count: 1/x-like for p < 0, log at 0. */
static double	count_score(int i, double p)
{
	double	ln_x;

	if (p > 1e-4 || p < -1e-4)
		return ((1.0 - custom_pow(i, p)) / p);
	ln_x = custom_ln(i);
	return (-ln_x - (p * ln_x * ln_x) / 2.0
		- (p * p * ln_x * ln_x * ln_x) / 6.0);
}

/* The scale that puts a transition on the empty grid at -1. */
static double	score_scale(double w_cell, double cell, double line)
{
	double	lowest;

	lowest = w_cell * cell + (1.0 - w_cell) * line;
	if (lowest == 0.0)
		return (0.0);
	return (-1.0 / lowest);
}

/*
** Factor of a line's digit entropy, normalized so that both lines of a
** transition on the empty grid sum to the weight; more constrained lines
** score higher.
*/
static void	init_entropy_scale(t_solver_state *puzzle, int size)
{
	double	norm;

	norm = 2.0 * size * puzzle->tables.constr_entropy_cum[size];
	puzzle->tables.selection_lut.entropy_scale = 0;
	if (norm > 0.0)
		puzzle->tables.selection_lut.entropy_scale = (float)(SCORE_UNIT
				* get_sel_line_entropy_weight(solver_params(puzzle), size)
				/ norm);
}

void	init_selection_lut(t_solver_state *puzzle, int size)
{
	const t_solver_params	*p;
	t_selection_lut			*lut;
	double					w_cell;
	double					scale;
	int						i;

	p = solver_params(puzzle);
	lut = &puzzle->tables.selection_lut;
	w_cell = get_sel_weight_cell_constr_ratio(p, size);
	scale = SCORE_UNIT * score_scale(w_cell,
			count_score(size, get_sel_power_cell(p, size)),
			count_score(size, get_sel_power_constr(p, size)));
	lut->cell_scores[0] = 0;
	lut->line_scores[0] = 0;
	i = 0;
	while (++i <= MAX_SIZE)
	{
		lut->cell_scores[i] = (int)(scale * w_cell
				* count_score(i, get_sel_power_cell(p, size)));
		lut->line_scores[i] = (int)(scale * (1.0 - w_cell) * 0.5
				* count_score(i, get_sel_power_constr(p, size)));
	}
	init_entropy_scale(puzzle, size);
}
