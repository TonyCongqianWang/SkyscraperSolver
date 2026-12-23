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
	.num_set_warp_0_le7 = 0.049822,
	.num_set_warp_1_le7 = 0.26911,
	.num_set_warp_2_le7 = 0.41871,
	.num_set_warp_0_s8 = 0.02,
	.num_set_warp_1_s8 = 0.384317,
	.num_set_warp_2_s8 = 0.98,
	.num_set_warp_0_s9 = 0.448181,
	.num_set_warp_1_s9 = 0.481529,
	.num_set_warp_2_s9 = 0.517729,
	.effective_depth_c0 = 8.0,
	.effective_depth_cd = -1.76728,
	.effective_depth_cs = 1.0602,
	.effective_depth_cdd = 1.57899222475541,
	.effective_depth_cds = -8.0,
	.effective_depth_css = 0.194589,
	.weight_cell_constr_ratio_le7 = 0.998,
	.weight_cell_constr_ratio_s8 = 0.998,
	.weight_cell_constr_ratio_s9 = 0.998,
	.weight_total_scale_le7 = 20000.0,
	.weight_total_scale_s8 = 20000.0,
	.weight_total_scale_s9 = 15000.0,
	.sel_weight_cell_constr_ratio_le7 = 0.0033,
	.sel_weight_cell_constr_ratio_s8 = 0.03,
	.sel_weight_cell_constr_ratio_s9 = 0.01,
	.sel_power_cell_le7 = -2.4612,
	.sel_power_cell_s8 = -0.405078,
	.sel_power_cell_s9 = -2.2944,
	.sel_power_constr_le7 = 1.95,
	.sel_power_constr_s8 = 2.0,
	.sel_power_constr_s9 = 1.6,
	.depth_warp_0_le7 = 0.0848,
	.depth_warp_0_s8 = 0.0399,
	.depth_warp_0_s9 = 0.02,
	.depth_warp_1_le7 = 0.2462,
	.depth_warp_1_s8 = 0.879447,
	.depth_warp_1_s9 = 0.740575,
	.depth_warp_2_le7 = 0.7716,
	.depth_warp_2_s8 = 0.98,
	.depth_warp_2_s9 = 0.760575,
	.check_min_entropy_p00 = 2054160,
	.check_min_entropy_p1_64 = 491858,
	.check_min_entropy_p25 = 729974,
	.check_min_entropy_p50 = 305726,
	.check_min_entropy_p100 = 2054160,
	.weight_total_scale_lin_le7 = -1596.0,
	.weight_total_scale_quad_le7 = -2000.0,
	.min_entropy_scale_le7 = 0.441318,
	.min_entropy_scale_lin_le7 = 1.0,
	.min_entropy_scale_quad_le7 = -0.5,
	.min_entropy_scale_s8 = 0.1,
	.sel_line_entropy_weight_le7 = -0.2,
	.sel_line_entropy_weight_s8 = -0.068,
	.sel_line_entropy_weight_s9 = -0.1,
	.cp_interval_min_width = 4.0,
};

const t_solver_params	*solver_params_default(void)
{
	return (&g_default_params);
}
