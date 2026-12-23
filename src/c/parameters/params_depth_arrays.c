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
#include <limits.h>

/*
** CHECK_MIN_ENTROPY interpolated between its five knots, times the size's
** scale, in whole entropy units. The cubic may leave the range of the knots;
** the result saturates at 0 and INT_MAX.
*/
static int	support_min_entropy(const t_solver_params *p, const double *w,
				double scale)
{
	double	value;

	value = w[0] * p->check_min_entropy_p00
		+ w[1] * p->check_min_entropy_p1_64
		+ w[2] * p->check_min_entropy_p25
		+ w[3] * p->check_min_entropy_p50
		+ w[4] * p->check_min_entropy_p100;
	value = value * scale + 0.5;
	if (value <= 0.0)
		return (0);
	if (value >= INT_MAX)
		return (INT_MAX);
	return ((int)value);
}

/*
** Columns count every set cell, givens included: the table is indexed by
** (depth, set cells) for the puzzle's board size.
*/
void	init_depth_arrays(t_solver_state *puzzle)
{
	const t_solver_params	*p;
	double					w[SCHEDULE_KNOT_COUNT];
	double					scale;
	int						i;
	int						area;

	p = solver_params(puzzle);
	area = puzzle->run.squared_size;
	scale = get_min_entropy_scale(p, puzzle->run.size);
	i = -1;
	while (++i < (area + 1) * (area + 1))
	{
		compute_catmull_weights(effective_depth(p, puzzle->run.size,
				i / (area + 1), i % (area + 1)), w);
		puzzle->config.tables.support_min_entropy[i / (area + 1)
			* DEPTH_STRIDE + i % (area + 1)]
			= support_min_entropy(p, w, scale);
	}
	puzzle->config.prepared_size = puzzle->run.size;
}

/* Prepares the tables when the size or the configuration changed. */
void	ensure_depth_arrays(t_solver_state *puzzle)
{
	solver_config_ensure(&puzzle->config);
	if (puzzle->config.prepared_size != puzzle->run.size)
		init_depth_arrays(puzzle);
}
