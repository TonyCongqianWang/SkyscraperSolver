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
# include "params_struct.h"

# define SCHEDULE_KNOT_COUNT 5
# define DEPTH_STRIDE 82
# define DEPTH_ARRAY_SIZE 6724

/*
** A depth schedule interpolates five knot parameters into one value per
** (depth, solver-assigned cells) bucket. Knots are byte offsets of members
** of t_solver_params, read from the configuration in force.
*/
typedef struct s_int_schedule
{
	int		*depth;
	size_t	knots[SCHEDULE_KNOT_COUNT];
}	t_int_schedule;

typedef struct s_double_schedule
{
	double	*depth;
	size_t	knots[SCHEDULE_KNOT_COUNT];
}	t_double_schedule;

/*
** Tables derived from the configuration for one board size. They are
** prepared before a solve and only read while it runs.
*/
typedef struct s_depth_tables
{
	int		prune_min_entropy[PRUNE_METHOD_COUNT][DEPTH_ARRAY_SIZE];
	int		lookahead_continue_min_entropy[DEPTH_ARRAY_SIZE];
	int		lookahead_constr_global_min_entropy[DEPTH_ARRAY_SIZE];
	int		main_continue_min_entropy[DEPTH_ARRAY_SIZE];
	int		main_constr_global_min_entropy[DEPTH_ARRAY_SIZE];
	double	lookahead_continue_slope[DEPTH_ARRAY_SIZE];
	double	period_coef_scale[DEPTH_ARRAY_SIZE];
	double	period_coef_unset[DEPTH_ARRAY_SIZE];
	double	constr_local_min_entropy[DEPTH_ARRAY_SIZE];
	double	constr_local_max_entropy[DEPTH_ARRAY_SIZE];
	double	lookahead_constr_local_min_entropy[DEPTH_ARRAY_SIZE];
	double	lookahead_constr_local_max_entropy[DEPTH_ARRAY_SIZE];
	double	main_continue_slope[DEPTH_ARRAY_SIZE];
	double	main_constr_local_min_entropy[DEPTH_ARRAY_SIZE];
	double	main_constr_local_max_entropy[DEPTH_ARRAY_SIZE];
}	t_depth_tables;

const t_depth_tables	*depth_tables(void);
int						schedule_int(double value);
void					compute_catmull_weights(double t, double *w);
void					init_depth_schedules_at(int d, const double *w);
void					init_depth_arrays(int size, int squared_size);
void					invalidate_depth_arrays(void);
void					ensure_depth_arrays(int size, int squared_size);
int						effective_depth_bucket(const t_solver_state *puzzle);

#endif
