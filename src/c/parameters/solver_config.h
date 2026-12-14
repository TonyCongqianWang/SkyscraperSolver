/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   solver_config.h                                    :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/12 10:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/12 10:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SOLVER_CONFIG_H
# define SOLVER_CONFIG_H
# include "params_struct.h"
# include "prune_method.h"

# define SCHEDULE_KNOT_COUNT 5
# define DEPTH_STRIDE 82
# define DEPTH_ARRAY_SIZE 6724

/*
** Tables derived from the configuration for one board size. They are
** prepared before a solve and only read while it runs. min_entropy_scale is
** the size's multiplier, already applied to the integer (entropy-unit)
** schedules.
*/
typedef struct s_depth_tables
{
	double	min_entropy_scale;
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
	double	la_period_coef_scale[DEPTH_ARRAY_SIZE];
	double	la_period_coef_unset[DEPTH_ARRAY_SIZE];
}	t_depth_tables;

/*
** A solver instance's configuration (t_solver_state.config). It is kept
** across puzzles: reset_instance_state does not touch it.
**   params         the instance's parameters. Without
**                  SKY_MUTABLE_PARAMETERS they always equal the compiled
**                  defaults, which solver_params then returns directly
**                  (params_config.h).
**   tables         prepared from the parameters for one board size.
**   prepared_size  the board size the tables hold; 0 when stale.
**   ready          0 in a zeroed instance, which solver_config_ensure
**                  gives the compiled defaults.
*/
typedef struct s_solver_config
{
	t_solver_params	params;
	t_depth_tables	tables;
	int				prepared_size;
	int				ready;
}	t_solver_config;

void	solver_config_ensure(t_solver_config *config);
# ifdef SKY_MUTABLE_PARAMETERS

void	solver_config_set(t_solver_config *config,
			const t_solver_params *values);
# endif

#endif
