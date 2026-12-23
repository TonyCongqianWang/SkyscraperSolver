/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   pruning_configs.c                                  :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/26 11:52:00 by towang            #+#    #+#             */
/*   Updated: 2026/06/26 11:52:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "pruning_configs.h"
#include "params_depth_arrays.h"

/*
** Configuration of a pruning method in depth bucket b. Visibility
** propagation uses its own minimum entropy also as the global limit of the
** lines it propagates.
*/
void	init_prune_cfg(t_prune_routine_cfg *cfg, const t_node_state *node,
		int method, int b)
{
	const t_depth_tables	*t;

	t = depth_tables(node->solver);
	cfg->min_entropy = t->prune_min_entropy[method][b];
	cfg->constr.min_entropy = t->constr_local_min_entropy[b];
	cfg->constr.max_entropy = t->constr_local_max_entropy[b];
	cfg->constr.global_min_entropy = cfg->min_entropy;
}

/* Check mode of the search in depth bucket b. */
t_check_mode	main_check_mode(const t_solver_state *puzzle, int b)
{
	const t_depth_tables	*t;
	t_check_mode			mode;

	t = depth_tables(puzzle);
	mode.run_constr = 1;
	mode.run_prop = 1;
	mode.continue_min_entropy = t->main_continue_min_entropy[b];
	mode.constr.min_entropy = t->main_constr_local_min_entropy[b];
	mode.constr.max_entropy = t->main_constr_local_max_entropy[b];
	mode.constr.global_min_entropy = t->main_constr_global_min_entropy[b];
	return (mode);
}
