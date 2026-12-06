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
# include "puzzle_structs.h"

double	get_period_multiplier(int method, int since);
double	get_sched_local_weight(void);

#endif
