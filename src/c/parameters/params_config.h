/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   params_config.h                                    :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/12 10:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/12 10:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PARAMS_CONFIG_H
# define PARAMS_CONFIG_H
# include "puzzle_structs.h"

/*
** Read access to an instance's configuration during a solve. Every
** instance owns its parameters (config.params), filled with the compiled
** defaults by solver_config_ensure. Builds without SKY_MUTABLE_PARAMETERS
** have no setter, so that copy always equals the defaults; there
** solver_params returns the constant default object itself, which lets LTO
** fold the values (a copy in a writable instance is not folded, const or
** not). The robustness harness checks this invariant.
*/
const t_solver_params	*solver_params(const t_solver_state *puzzle);
/* The weight of the board size (node_selection.h). */
double					get_sel_candidate_weight(
							const t_solver_params *params, int size);

#endif
