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
** Read access to an instance's configuration during a solve. In builds
** without SKY_MUTABLE_PARAMETERS solver_params returns the compiled
** defaults whatever the instance, so they stay visible as constants.
*/
const t_solver_params	*solver_params(const t_solver_state *puzzle);
const t_depth_tables	*depth_tables(const t_solver_state *puzzle);

#endif
