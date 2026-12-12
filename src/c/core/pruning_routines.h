/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   pruning_routines.h                                 :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/20 23:59:00 by towang            #+#    #+#             */
/*   Updated: 2026/06/20 23:59:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PRUNING_ROUTINES_H
# define PRUNING_ROUTINES_H

# include "grid_interface.h"
# include "strategy_config.h"

/*
** A method only runs while the entropy is at least min_entropy. Visibility
** propagation also limits its lines by relative line entropy (constr);
** lookahead probes run the lookahead check mode.
*/
typedef struct s_prune_routine_config
{
	int					min_entropy;
	t_constr_limits		constr;
	t_lookahead_config	lookahead;
}	t_prune_routine_cfg;

void	run_pruning_routine(t_solver_state *puzzle,
			const t_prune_routine_cfg *cfg, int method, unsigned int lines);

#endif
