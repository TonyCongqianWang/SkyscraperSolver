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

# define PARAM_COUNT 118

/*
** The raw algorithm parameters. Each solver instance holds its
** configuration (params_config.h); solver_params_default() is the
** compiled default, which builds without SKY_MUTABLE_PARAMETERS use
** for every instance. Solves only read it.
*/
typedef struct s_solver_params
{
	double	sel_period_scale_le7;
	double	sel_period_scale_s8;
	double	sel_period_scale_s9;
	double	sel_compact_period_le7;
	double	sel_compact_period_s8;
	double	sel_compact_period_s9;
	double	sel_rescore_period_le7;
	double	sel_rescore_period_s8;
	double	sel_rescore_period_s9;
	double	sel_sort_period_le7;
	double	sel_sort_period_s8;
	double	sel_sort_period_s9;
	double	num_set_warp_0_le7;
	double	num_set_warp_1_le7;
	double	num_set_warp_2_le7;
	double	num_set_warp_0_s8;
	double	num_set_warp_1_s8;
	double	num_set_warp_2_s8;
	double	num_set_warp_0_s9;
	double	num_set_warp_1_s9;
	double	num_set_warp_2_s9;
	double	effective_depth_c0;
	double	effective_depth_cd;
	double	effective_depth_cs;
	double	effective_depth_cdd;
	double	effective_depth_cds;
	double	effective_depth_css;
	double	weight_cell_constr_ratio_le7;
	double	weight_cell_constr_ratio_s8;
	double	weight_cell_constr_ratio_s9;
	double	weight_total_scale_le7;
	double	weight_total_scale_s8;
	double	weight_total_scale_s9;
	double	sel_weight_cell_constr_ratio_le7;
	double	sel_weight_cell_constr_ratio_s8;
	double	sel_weight_cell_constr_ratio_s9;
	double	sel_power_cell_le7;
	double	sel_power_cell_s8;
	double	sel_power_cell_s9;
	double	sel_power_constr_le7;
	double	sel_power_constr_s8;
	double	sel_power_constr_s9;
	double	depth_warp_0_le7;
	double	depth_warp_0_s8;
	double	depth_warp_0_s9;
	double	depth_warp_1_le7;
	double	depth_warp_1_s8;
	double	depth_warp_1_s9;
	double	depth_warp_2_le7;
	double	depth_warp_2_s8;
	double	depth_warp_2_s9;
	double	sel_period_coef_sqrt;
	double	sel_period_coef_inv;
	double	cp_period_coef_scale_p00;
	double	cp_line_min_entropy_p00;
	double	cp_line_max_entropy_p00;
	double	cp_period_coef_scale_p1_64;
	double	cp_period_coef_scale_p25;
	double	cp_period_coef_scale_p50;
	double	cp_period_coef_scale_p100;
	double	cp_line_period_coef_scale_p00;
	double	cp_line_period_coef_scale_p1_64;
	double	cp_line_period_coef_scale_p25;
	double	cp_line_period_coef_scale_p50;
	double	cp_line_period_coef_scale_p100;
	double	cp_line_min_entropy_p1_64;
	double	cp_line_min_entropy_p25;
	double	cp_line_min_entropy_p50;
	double	cp_line_min_entropy_p100;
	double	cp_line_max_entropy_p1_64;
	double	cp_line_max_entropy_p25;
	double	cp_line_max_entropy_p50;
	double	cp_line_max_entropy_p100;
	int		cp_min_entropy_p00;
	int		cp_min_entropy_p1_64;
	int		cp_min_entropy_p25;
	int		cp_min_entropy_p50;
	int		cp_min_entropy_p100;
	int		probe_min_entropy_p00;
	int		probe_min_entropy_p1_64;
	int		probe_min_entropy_p25;
	int		probe_min_entropy_p50;
	int		probe_min_entropy_p100;
	int		check_cont_min_entropy_p00;
	int		check_cont_min_entropy_p1_64;
	int		check_cont_min_entropy_p25;
	int		check_cont_min_entropy_p50;
	int		check_cont_min_entropy_p100;
	int		check_min_entropy_p00;
	int		check_min_entropy_p1_64;
	int		check_min_entropy_p25;
	int		check_min_entropy_p50;
	int		check_min_entropy_p100;
	double	check_line_min_entropy_p00;
	double	check_line_min_entropy_p1_64;
	double	check_line_min_entropy_p25;
	double	check_line_min_entropy_p50;
	double	check_line_min_entropy_p100;
	double	check_line_max_entropy_p00;
	double	check_line_max_entropy_p1_64;
	double	check_line_max_entropy_p25;
	double	check_line_max_entropy_p50;
	double	check_line_max_entropy_p100;
	double	weight_total_scale_lin_le7;
	double	weight_total_scale_quad_le7;
	double	min_entropy_scale_le7;
	double	min_entropy_scale_lin_le7;
	double	min_entropy_scale_quad_le7;
	double	min_entropy_scale_s8;
	double	sel_line_entropy_weight_le7;
	double	sel_line_entropy_weight_s8;
	double	sel_line_entropy_weight_s9;
	double	probe_clock_value_share;
	double	probe_period_coef_scale_p00;
	double	probe_period_coef_scale_p1_64;
	double	probe_period_coef_scale_p25;
	double	probe_period_coef_scale_p50;
	double	probe_period_coef_scale_p100;
}	t_solver_params;

const t_solver_params	*solver_params_default(void);

#endif
