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

t_probe_depth	get_probe_depth(int method, int nesting)
{
	t_probe_depth	depth;

	depth.positive = 0;
	depth.negative = 0;
	if (method >= PRUNE_D1 && nesting < MAX_LOOKAHEAD_DEPTH)
		depth = g_probe_depths[nesting][method - PRUNE_D1];
	return (depth);
}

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
	cfg->lookahead.depth = get_probe_depth(method,
			node->tree.lookahead_depth);
	cfg->lookahead.passes = LOOKAHEAD_BOTH;
	cfg->lookahead.check_mode = lookahead_check_mode(node->solver, b);
}

/*
** Check modes of depth bucket b: probes and the main search propagate
** with separate thresholds.
*/
t_check_mode	lookahead_check_mode(const t_solver_state *puzzle, int b)
{
	const t_depth_tables	*t;
	t_check_mode			mode;

	t = depth_tables(puzzle);
	mode.run_constr = 1;
	mode.run_prop = 1;
	mode.continue_min_entropy = t->lookahead_continue_min_entropy[b];
	mode.continue_slope = t->lookahead_continue_slope[b];
	mode.constr.min_entropy = t->lookahead_constr_local_min_entropy[b];
	mode.constr.max_entropy = t->lookahead_constr_local_max_entropy[b];
	mode.constr.global_min_entropy
		= t->lookahead_constr_global_min_entropy[b];
	return (mode);
}

t_check_mode	main_check_mode(const t_solver_state *puzzle, int b)
{
	const t_depth_tables	*t;
	t_check_mode			mode;

	t = depth_tables(puzzle);
	mode.run_constr = 1;
	mode.run_prop = 1;
	mode.continue_min_entropy = t->main_continue_min_entropy[b];
	mode.continue_slope = t->main_continue_slope[b];
	mode.constr.min_entropy = t->main_constr_local_min_entropy[b];
	mode.constr.max_entropy = t->main_constr_local_max_entropy[b];
	mode.constr.global_min_entropy = t->main_constr_global_min_entropy[b];
	return (mode);
}
