/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   pruning_configs.h                                  :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/21 15:28:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/21 15:28:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PRUNING_CONFIGS_H
# define PRUNING_CONFIGS_H
# include "pruning_routines.h"
# include "lookahead_depth.h"

t_probe_depth	get_probe_depth(int method, int nesting);
void			init_prune_cfg(t_prune_routine_cfg *cfg,
					const t_node_state *node, int method, int b);
t_check_mode	lookahead_check_mode(const t_solver_state *puzzle, int b);
t_check_mode	main_check_mode(const t_solver_state *puzzle, int b);

#endif
