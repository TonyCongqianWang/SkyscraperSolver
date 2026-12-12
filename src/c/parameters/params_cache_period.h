/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   params_cache_period.h                              :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/22 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/22 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PARAMS_CACHE_PERIOD_H
# define PARAMS_CACHE_PERIOD_H

# include "strategy_config.h"
# include "params_struct.h"

double	get_sel_period_scale(const t_solver_params *p, int size);
double	get_cache_period_scale(const t_solver_params *p, int size,
			t_order_refresh operation);

#endif
