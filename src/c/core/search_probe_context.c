/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_probe_context.c                             :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:42 by towang            #+#    #+#             */
/*   Updated: 2026/06/18 16:17:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "search_context.h"
#include "tree_search.h"
#include "solution_storage.h"
#include "fixed_cells.h"

static void	save_probe_base_fixed(t_node_state *node)
{
	t_lookahead_ctx	*ctx;
	int				i;

	ctx = node->lookahead_ctx;
	if (!ctx || ctx->probe_pass != LOOKAHEAD_POS)
		return ;
	i = -1;
	while (++i < FIXED_WORDS)
		ctx->probe_base_fixed[i] = node->domain.fixed[i];
	ctx->probe_nesting_depth = node->tree.lookahead_depth + 1;
}

static void	prepare_probe(t_solver_state *puzzle, int depth)
{
	t_node_state	*node;
	int				target;

	node = puzzle->run.cur_node;
	if (node->tree.lookahead_depth == 0)
		node->tree.unbounded_depth = node->tree.depth;
	if (depth < 0)
	{
		node->tree.neg_lookahead_depth++;
		depth = -depth;
	}
	target = node->domain.num_unset - depth;
	if (target < 0)
		target = 0;
	node->search_policy.mode = SEARCH_DFS;
	node->search_policy.branch.cache_refresh = CACHE_REFRESH_STALE;
	node->search_policy.branch.eligibility = CANDIDATES_VALID;
	set_search_bounds(node, node->tree.depth + depth, target);
	node->tree.lookahead_depth++;
}

int	enter_probe(t_solver_state *puzzle, const t_probe_request *request,
			t_node_state *saved)
{
	rollback_provisional_solution(puzzle);
	work_add(&puzzle->work, WORK_NODE_COPY, 1);
	*saved = *puzzle->run.cur_node;
	if (request->depth > 1)
		save_probe_base_fixed(saved);
	prepare_probe(puzzle, request->depth);
	puzzle->run.cur_node->search_policy.check = request->check_mode;
	if (has_reached_terminal_state(puzzle->run.cur_node))
		return (0);
	apply_search_transition(puzzle, request->next, request->depth < 0);
	return (1);
}
