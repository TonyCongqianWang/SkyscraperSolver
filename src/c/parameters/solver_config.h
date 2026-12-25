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

/*
** A solver instance's configuration (t_solver_state.config). It is kept
** across puzzles: reset_instance_state does not touch it.
**   params         the instance's parameters. Without
**                  SKY_MUTABLE_PARAMETERS they always equal the compiled
**                  defaults, which solver_params then returns directly
**                  (params_config.h).
**   prepared_size  the board size the instance's size tables were prepared
**                  for with these parameters; 0 when stale.
**   ready          0 in a zeroed instance, which solver_config_ensure
**                  gives the compiled defaults.
*/
typedef struct s_solver_config
{
	t_solver_params	params;
	int				prepared_size;
	int				ready;
}	t_solver_config;

void	solver_config_ensure(t_solver_config *config);
# ifdef SKY_MUTABLE_PARAMETERS

void	solver_config_set(t_solver_config *config,
			const t_solver_params *values);
# endif

#endif
