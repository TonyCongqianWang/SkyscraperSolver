/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection_cache_rescore.c                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/08/04 17:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/08/04 17:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "node_selection_cache.h"
#include "node_selection_score.h"
#include "transition_scoring.h"
#include "grid_availability.h"
#include "fixed_cells.h"
#include "pruning_schedule.h"

/*
** Rescores the entries still valid. Ties in the score go to the entry with
** less entropy left in its row and column, from the line entropies at this
** rescore.
*/
void	rescore_cache_entries(t_node_state *node, t_node_order *cache)
{
	t_node_transition	entry;
	int					lines[MAX_N_CONSTR_PAIRS];
	int					i;

	i = -1;
	while (++i < 2 * node->size)
		lines[i] = line_entropy(node, i);
	i = -1;
	while (++i < cache->items.count)
	{
		entry = cache->items.entries[i];
		if (!is_cell_fixed(node, entry.cell_idx)
			&& is_valid_value(node, entry.cell_idx, entry.cell_val))
		{
			score_transition_strat(node, &entry);
			entry.line_entropy = lines[entry.cell_idx % node->size]
				+ lines[node->size + entry.cell_idx / node->size];
			if (entry.score != cache->items.entries[i].score
				|| entry.line_entropy != cache->items.entries[i].line_entropy)
				cache->state.order_dirty = 1;
			cache->items.entries[i] = entry;
		}
	}
}
