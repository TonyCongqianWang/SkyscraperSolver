/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_lookahead.h                                  :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/09 16:48:00 by towang            #+#    #+#             */
/*   Updated: 2026/06/09 16:48:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PRUNE_LOOKAHEAD_H
# define PRUNE_LOOKAHEAD_H

# include "puzzle_structs.h"
# include "strategy_config.h"

void				run_lookahead(t_solver_state *puzzle,
						const t_lookahead_config *config, unsigned int lines,
						int records_scores);
t_lookahead_pass	get_enabled_passes(const t_node_state *node,
						const t_lookahead_config *config);

#endif
