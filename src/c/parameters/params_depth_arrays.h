/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   params_depth_arrays.h                              :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/09/03 14:30:00 by towang            #+#    #+#             */
/*   Updated: 2026/09/03 14:30:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PARAMS_DEPTH_ARRAYS_H
# define PARAMS_DEPTH_ARRAYS_H
# include "puzzle_structs.h"
# include "params_config.h"

void	compute_catmull_weights(double t, double *w);
void	init_depth_arrays(t_solver_state *puzzle);
void	ensure_depth_arrays(t_solver_state *puzzle);
int		effective_depth_bucket(const t_solver_state *puzzle);

#endif
