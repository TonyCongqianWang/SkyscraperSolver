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

/*
** Columns count every set cell, givens included: the table is indexed by
** (depth, set cells) for the puzzle's board size.
*/
void	init_depth_arrays(t_solver_state *puzzle)
{
	const t_solver_params	*p;
	int						d;
	int						assigned;
	int						area;
	double					w[SCHEDULE_KNOT_COUNT];

	p = solver_params(puzzle);
	area = puzzle->run.squared_size;
	puzzle->config.tables.min_entropy_scale
		= get_min_entropy_scale(p, puzzle->run.size);
	d = -1;
	while (++d <= area)
	{
		assigned = -1;
		while (++assigned <= area)
		{
			compute_catmull_weights(effective_depth(p, puzzle->run.size, d,
					assigned), w);
			init_depth_schedules_at(p, &puzzle->config.tables,
				d * DEPTH_STRIDE + assigned, w);
		}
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
