/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_lookahead_loop.c                             :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/05 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/11/05 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "prune_lookahead.h"
#include "strategy_routing.h"
#include "node_selection_cache.h"
#include "search_context.h"
#include "tree_search.h"
#include "solution_storage.h"

static int	prepare_lookahead_cache(t_solver_state *puzzle)
{
	t_node_select_config	ns_cfg;

	select_node_select_config(puzzle, &ns_cfg);
	rebuild_cache_if_stale(puzzle, &ns_cfg, 1);
	return (!puzzle->run.search_failed && isolate_node_order(puzzle));
}

/*
** Probes, in order, every valid transition of a cell whose row or column is
** in the frozen line set.
*/
static void	execute_lookahead(t_solver_state *puzzle,
				const t_lookahead_config *config, t_lookahead_pass passes,
				t_lookahead_ctx *ctx)
{
	ctx->positive_probe_depth = config->depth.positive;
	ctx->curr_index = 0;
	if (!prepare_lookahead_cache(puzzle))
		return ;
	if (passes & LOOKAHEAD_POS)
		run_tree_search(puzzle, config, LOOKAHEAD_POS);
	if ((passes & LOOKAHEAD_NEG) && !puzzle->run.search_failed
		&& !solution_limit_reached(puzzle))
		run_tree_search(puzzle, config, LOOKAHEAD_NEG);
}

t_lookahead_pass	get_enabled_passes(const t_node_state *node,
						const t_lookahead_config *config)
{
	t_lookahead_pass	passes;

	passes = config->passes;
	if (config->depth.positive <= 0)
		passes &= ~LOOKAHEAD_POS;
	if (config->depth.negative <= 0
		|| node->tree.neg_lookahead_depth >= MAX_NEG_LOOKAHEAD_DEPTH)
		passes &= ~LOOKAHEAD_NEG;
	return (passes);
}

void	run_lookahead(t_solver_state *puzzle, const t_lookahead_config *config,
			unsigned int lines, int records_scores)
{
	t_lookahead_pass	passes;
	t_node_state		*node;
	t_lookahead_ctx		*ctx;
	t_search_scope		saved;

	node = puzzle->run.cur_node;
	if (solution_limit_reached(puzzle) || lines == 0
		|| node->tree.lookahead_depth >= MAX_LOOKAHEAD_DEPTH)
		return ;
	passes = get_enabled_passes(node, config);
	if (passes == LOOKAHEAD_NONE)
		return ;
	ctx = &puzzle->run.lookahead_stack[node->tree.lookahead_depth];
	ctx->records_scores = records_scores;
	enter_lookahead(node, ctx, lines, &saved);
	execute_lookahead(puzzle, config, passes, ctx);
	leave_lookahead(node, &saved);
	if (records_scores)
		node_order_finish_lookahead(node, passes);
}
