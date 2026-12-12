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
** Board size the depth tables were prepared for; 0 when the configuration
** changed since.
*/
static int	g_prepared_size;

void	init_depth_arrays(int size, int squared_size)
{
	int		b;
	int		d;
	int		assigned;
	double	w[SCHEDULE_KNOT_COUNT];

	d = -1;
	while (++d <= squared_size)
	{
		assigned = -1;
		while (++assigned <= squared_size)
		{
			b = d * DEPTH_STRIDE + assigned;
			compute_catmull_weights(effective_depth(size, d,
					squared_size - assigned, 0), w);
			init_depth_schedules_at(b, w);
		}
	}
	g_prepared_size = size;
}

/*
** Columns count solver assignments, so one table serves every given count
** at the same board size.
*/
void	invalidate_depth_arrays(void)
{
	g_prepared_size = 0;
}

void	ensure_depth_arrays(int size, int squared_size)
{
	if (g_prepared_size != size)
		init_depth_arrays(size, squared_size);
}
