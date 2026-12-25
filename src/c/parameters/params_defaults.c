/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   params_defaults.c                                  :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/11 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/11 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

/* Generated from config/parameters.toml by skyscraper_tools.parameters. */
/* Do not edit: change the registry and run make generate. */

#include "params_struct.h"

static const t_solver_params	g_default_params = {
	.sel_failure_weight_le7 = 0.2,
	.sel_failure_weight_s8 = 0.2,
	.sel_failure_weight_s9 = 0.2,
	.sel_clue_weight = 0.1,
	.sel_distance_weight = 1.25,
	.check_wait_clue = 3,
	.search_restart_nodes = 60,
	.search_restart_levels = 4,
};

const t_solver_params	*solver_params_default(void)
{
	return (&g_default_params);
}
