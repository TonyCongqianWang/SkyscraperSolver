/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection_cache.c                        :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/08/04 17:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/08/04 17:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "node_selection_cache.h"
#include "node_selection_eval.h"
#include "node_selection_score.h"

int	isolate_node_order(t_solver_state *puzzle)
{
	t_node_state	*n;
	t_node_order	*parent;

	n = puzzle->run.cur_node;
	parent = n->order_cache;
	if (parent->state.build_depth == n->tree.depth)
		return (1);
	if (puzzle->order_stack.top_idx + 1 >= MAX_STACK_DEPTH)
	{
		puzzle->run.search_failed = 1;
		return (0);
	}
	puzzle->order_stack.top_idx++;
	n->order_cache = &puzzle->order_stack
		.orders[puzzle->order_stack.top_idx];
	copy_node_order(&puzzle->work, n->order_cache, parent);
	n->order_cache->state.build_depth = n->tree.depth;
	if (puzzle->order_stack.top_idx > puzzle->order_stack.built_top)
		puzzle->order_stack.built_top = puzzle->order_stack.top_idx;
	return (1);
}

void	build_node_order(t_solver_state *puzzle, t_node_select_config *config)
{
	t_node_state	*node;
	t_node_order	*cache;
	int				i;

	if (!isolate_node_order(puzzle))
		return ;
	node = puzzle->run.cur_node;
	cache = node->order_cache;
	if (cache->state.refresh_entropy[ORDER_COMPACT] < 0)
		collect_cache_entries(puzzle, cache, config);
	else
		compact_cache_entries(node, cache);
	rescore_cache_entries(node, cache);
	recalculate_cache_scores(node, cache);
	sort_cached_orders(node, cache, config->criterion);
	cache->state.scores_dirty = 0;
	i = -1;
	while (++i < ORDER_REFRESH_COUNT)
		cache->state.refresh_entropy[i] = node->domain.remaining_entropy;
}
