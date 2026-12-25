/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   params_struct.h                                    :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/11 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/11 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

/* Generated from config/parameters.toml by skyscraper_tools.parameters. */
/* Do not edit: change the registry and run make generate. */

#ifndef PARAMS_STRUCT_H
# define PARAMS_STRUCT_H

# define PARAM_COUNT 8

/*
** The raw algorithm parameters. Each solver instance holds its
** configuration (params_config.h); solver_params_default() is the
** compiled default, which builds without SKY_MUTABLE_PARAMETERS use
** for every instance. Solves only read it.
*/
typedef struct s_solver_params
{
	double	sel_failure_weight_le7;
	double	sel_failure_weight_s8;
	double	sel_failure_weight_s9;
	double	sel_clue_weight;
	double	sel_distance_weight;
	int		check_wait_clue;
	int		search_restart_nodes;
	int		search_restart_levels;
}	t_solver_params;

const t_solver_params	*solver_params_default(void);

#endif
