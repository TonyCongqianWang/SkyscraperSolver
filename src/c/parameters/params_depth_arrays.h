/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   params_depth_arrays.h                              :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/09/03 14:30:00 by towang            #+#    #+#             */
/*   Updated: 2026/09/03 14:30:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PARAMS_DEPTH_ARRAYS_H
# define PARAMS_DEPTH_ARRAYS_H
# include <stddef.h>
# include "puzzle_structs.h"
# include "params_config.h"

/*
** A depth schedule interpolates five knot parameters into one value per
** (depth, solver-assigned cells) bucket of one table. The table and the
** knots are byte offsets: of the table in t_depth_tables and of the knot
** members in t_solver_params.
*/
typedef struct s_depth_schedule
{
	size_t	table;
	size_t	knots[SCHEDULE_KNOT_COUNT];
}	t_depth_schedule;

int		schedule_int(double value);
void	compute_catmull_weights(double t, double *w);
void	init_depth_schedules_at(const t_solver_params *p, t_depth_tables *t,
			int d, const double *w);
void	init_depth_arrays(t_solver_state *puzzle);
void	ensure_depth_arrays(t_solver_state *puzzle);
int		effective_depth_bucket(const t_solver_state *puzzle);

#endif
