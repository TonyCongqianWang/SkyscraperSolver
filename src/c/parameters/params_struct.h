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

# define PARAM_COUNT 173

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
	double	sched_local_weight;
	int		lookahead_continue_min_entropy_p00;
	double	lookahead_continue_slope_p00;
	double	period_coef_scale_p00;
	double	period_coef_unset_p00;
	double	constr_local_min_entropy_p00;
	double	constr_local_max_entropy_p00;
	double	lookahead_constr_local_min_entropy_p00;
	double	lookahead_constr_local_max_entropy_p00;
	int		lookahead_continue_min_entropy_p1_64;
	int		lookahead_continue_min_entropy_p25;
	int		lookahead_continue_min_entropy_p50;
	int		lookahead_continue_min_entropy_p100;
	double	lookahead_continue_slope_p1_64;
	double	lookahead_continue_slope_p25;
	double	lookahead_continue_slope_p50;
	double	lookahead_continue_slope_p100;
	double	period_coef_scale_p1_64;
	double	period_coef_scale_p25;
	double	period_coef_scale_p50;
	double	period_coef_scale_p100;
	double	period_coef_unset_p1_64;
	double	period_coef_unset_p25;
	double	period_coef_unset_p50;
	double	period_coef_unset_p100;
	double	constr_local_min_entropy_p1_64;
	double	constr_local_min_entropy_p25;
	double	constr_local_min_entropy_p50;
	double	constr_local_min_entropy_p100;
	double	constr_local_max_entropy_p1_64;
	double	constr_local_max_entropy_p25;
	double	constr_local_max_entropy_p50;
	double	constr_local_max_entropy_p100;
	double	lookahead_constr_local_min_entropy_p1_64;
	double	lookahead_constr_local_min_entropy_p25;
	double	lookahead_constr_local_min_entropy_p50;
	double	lookahead_constr_local_min_entropy_p100;
	double	lookahead_constr_local_max_entropy_p1_64;
	double	lookahead_constr_local_max_entropy_p25;
	double	lookahead_constr_local_max_entropy_p50;
	double	lookahead_constr_local_max_entropy_p100;
	int		prune_min_entropy_constr_p00;
	int		prune_min_entropy_constr_p1_64;
	int		prune_min_entropy_constr_p25;
	int		prune_min_entropy_constr_p50;
	int		prune_min_entropy_constr_p100;
	int		prune_min_entropy_d1_p00;
	int		prune_min_entropy_d1_p1_64;
	int		prune_min_entropy_d1_p25;
	int		prune_min_entropy_d1_p50;
	int		prune_min_entropy_d1_p100;
	int		lookahead_constr_global_min_entropy_p00;
	int		lookahead_constr_global_min_entropy_p1_64;
	int		lookahead_constr_global_min_entropy_p25;
	int		lookahead_constr_global_min_entropy_p50;
	int		lookahead_constr_global_min_entropy_p100;
	int		main_continue_min_entropy_p00;
	int		main_continue_min_entropy_p1_64;
	int		main_continue_min_entropy_p25;
	int		main_continue_min_entropy_p50;
	int		main_continue_min_entropy_p100;
	int		main_constr_global_min_entropy_p00;
	int		main_constr_global_min_entropy_p1_64;
	int		main_constr_global_min_entropy_p25;
	int		main_constr_global_min_entropy_p50;
	int		main_constr_global_min_entropy_p100;
	double	main_continue_slope_p00;
	double	main_continue_slope_p1_64;
	double	main_continue_slope_p25;
	double	main_continue_slope_p50;
	double	main_continue_slope_p100;
	double	main_constr_local_min_entropy_p00;
	double	main_constr_local_min_entropy_p1_64;
	double	main_constr_local_min_entropy_p25;
	double	main_constr_local_min_entropy_p50;
	double	main_constr_local_min_entropy_p100;
	double	main_constr_local_max_entropy_p00;
	double	main_constr_local_max_entropy_p1_64;
	double	main_constr_local_max_entropy_p25;
	double	main_constr_local_max_entropy_p50;
	double	main_constr_local_max_entropy_p100;
	double	weight_total_scale_lin_le7;
	double	weight_total_scale_quad_le7;
	double	min_entropy_scale_le7;
	double	min_entropy_scale_lin_le7;
	double	min_entropy_scale_quad_le7;
	double	min_entropy_scale_s8;
	double	sel_line_entropy_weight_le7;
	double	sel_line_entropy_weight_s8;
	double	sel_line_entropy_weight_s9;
	double	sel_drop_pos_weight_le7;
	double	sel_drop_pos_weight_s8;
	double	sel_drop_pos_weight_s9;
	double	sel_drop_neg_weight_le7;
	double	sel_drop_neg_weight_s8;
	double	sel_drop_neg_weight_s9;
	double	sel_drop_prod_weight_le7;
	double	sel_drop_prod_weight_s8;
	double	sel_drop_prod_weight_s9;
	double	sel_drop_tie_window_le7;
	double	sel_drop_tie_window_s8;
	double	sel_drop_tie_window_s9;
	double	sel_tie_value_weight_le7;
	double	sel_tie_value_weight_s8;
	double	sel_tie_value_weight_s9;
	double	sel_tie_same_value_le7;
	double	sel_tie_same_value_s8;
	double	sel_tie_same_value_s9;
	double	la_value_total_weight;
	double	la_value_local_weight;
	double	la_period_coef_scale_p00;
	double	la_period_coef_scale_p1_64;
	double	la_period_coef_scale_p25;
	double	la_period_coef_scale_p50;
	double	la_period_coef_scale_p100;
	double	la_period_coef_unset_p00;
	double	la_period_coef_unset_p1_64;
	double	la_period_coef_unset_p25;
	double	la_period_coef_unset_p50;
	double	la_period_coef_unset_p100;
}	t_solver_params;

const t_solver_params	*solver_params_default(void);

#endif
