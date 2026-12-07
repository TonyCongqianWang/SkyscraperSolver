/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection_cache_lookahead.c                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/06 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/11/06 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "node_selection_cache.h"

static int	entry_matches(const t_node_order *cache, int i,
				t_node_transition next)
{
	return (i >= 0 && i < cache->items.count
		&& cache->items.entries[i].cell_idx == next.cell_idx
		&& cache->items.entries[i].cell_val == next.cell_val);
}

/*
** Each (cell, value) occurs at most once in the order, so the lookahead
** scan index, which still points at the probed entry, locates it directly.
** The linear search is only a fallback if the order changed meanwhile.
** Only D1, the scoring method, records observations. Each stores the
** entropy drop of its probe, which later nodes subtract from their own.
*/
void	node_order_record_probe(t_node_state *node, t_node_transition next,
			t_lookahead_pass pass, int entropy)
{
	t_node_order	*cache;
	int				i;
	int				drop;

	cache = node->order_cache;
	if (!cache || !node->lookahead_ctx || !node->lookahead_ctx->records_scores)
		return ;
	i = node->lookahead_ctx->curr_index;
	if (!entry_matches(cache, i, next))
	{
		i = 0;
		while (i < cache->items.count && !entry_matches(cache, i, next))
			i++;
		if (i == cache->items.count)
			return ;
	}
	drop = node->domain.remaining_entropy - entropy;
	if (pass == LOOKAHEAD_NEG)
		cache->items.meta[i].drop_neg = drop;
	else
		cache->items.meta[i].drop_pos = drop;
}

void	node_order_finish_lookahead(t_node_state *node,
			t_lookahead_pass passes)
{
	if (node->tree.lookahead_depth != 0 || passes != LOOKAHEAD_BOTH)
		return ;
	node->order_cache->state.lookahead_build_entropy
		= node->domain.remaining_entropy;
	node->order_cache->state.scores_dirty = 1;
}
