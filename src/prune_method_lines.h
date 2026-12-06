/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_method_lines.h                               :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/06 16:44:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/06 16:44:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PRUNE_METHOD_LINES_H
# define PRUNE_METHOD_LINES_H
# include "pruning_routines.h"

unsigned int	method_lines(t_solver_state *puzzle,
					const t_prune_routine_cfg *cfg, int method,
					unsigned int open);

#endif
