/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   params_math.h                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/18 16:17:00 by towang            #+#    #+#             */
/*   Updated: 2026/06/26 13:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PARAMS_MATH_H
# define PARAMS_MATH_H

# include "params_struct.h"

/* Registry range of WEIGHT_TOTAL_SCALE_*; floor of the threshold multiplier */
# define WEIGHT_TOTAL_SCALE_MIN 1500.0
# define WEIGHT_TOTAL_SCALE_MAX 20000.0
# define MIN_ENTROPY_SCALE_FLOOR 0.05

/* Size-indexed accessors of a configuration (solver_params). */
double	get_weight_cell_constr_ratio(const t_solver_params *p, int size);
double	get_weight_total_scale(const t_solver_params *p, int size);
double	get_min_entropy_scale(const t_solver_params *p, int size);
double	get_sel_weight_cell_constr_ratio(const t_solver_params *p, int size);
double	get_sel_power_cell(const t_solver_params *p, int size);
double	get_sel_power_constr(const t_solver_params *p, int size);
double	get_sel_line_entropy_weight(const t_solver_params *p, int size);
double	get_sel_drop_pos_weight(const t_solver_params *p, int size);
double	get_sel_drop_neg_weight(const t_solver_params *p, int size);
double	get_sel_drop_prod_weight(const t_solver_params *p, int size);
double	get_sel_drop_tie_window(const t_solver_params *p, int size);
double	get_sel_tie_value_weight(const t_solver_params *p, int size);
double	get_sel_tie_same_value(const t_solver_params *p, int size);
double	get_depth_warp(const t_solver_params *p, int size, int idx);

double	get_num_set_warp(const t_solver_params *p, int size, int idx);
double	effective_depth(const t_solver_params *p, int size, int depth,
			int assigned);

#endif
