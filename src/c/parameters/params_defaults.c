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
	.sel_open_weight_le7 = 12.0,
	.sel_open_weight_s8 = 12.0,
	.sel_open_weight_s9 = 12.0,
	.sel_failure_weight = 1.0,
};

const t_solver_params	*solver_params_default(void)
{
	return (&g_default_params);
}
