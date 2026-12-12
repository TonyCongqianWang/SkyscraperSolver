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

/* Size-indexed accessors of the configuration in force (solver_params). */
double	get_weight_cell_constr_ratio(int size);
double	get_weight_total_scale(int size);
double	get_sel_weight_cell_constr_ratio(int size);
double	get_sel_power_cell(int size);
double	get_sel_power_constr(int size);
double	get_lookahead_score_weight_split0(int size);
double	get_lookahead_score_weight_split1(int size);
double	get_lookahead_entropy_weight(int size);
double	get_depth_warp(int size, int idx);

double	get_num_set_warp(int size, int idx);
double	effective_depth(int size, int depth, int num_unset,
			int given_count);

#endif
