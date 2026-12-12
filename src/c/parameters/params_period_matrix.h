/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   params_period_matrix.h                             :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/06 16:44:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/06 16:44:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PARAMS_PERIOD_MATRIX_H
# define PARAMS_PERIOD_MATRIX_H
# include "params_struct.h"
# include "prune_method.h"

double	get_period_multiplier(const t_solver_params *p, int method, int since);
double	get_sched_local_weight(const t_solver_params *p);
double	get_priority_factor(const t_solver_params *p, int method, int level);
double	get_sched_level_weight(const t_solver_params *p, int level, int local);

#endif
