/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection_cache_compact.c                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/30 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/30 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "node_selection_eval.h"
#include "grid_availability.h"
#include "fixed_cells.h"
#include "node_selection_score.h"

static int	cache_entry_valid(t_node_state *node, t_order_items *items,
			int idx)
{
	int	keep;

	work_micro_begin(&node->solver->work, WORK_COMPACT_CHECK);
	work_add(&node->solver->work, WORK_COMPACT_CHECK, 1);
	keep = !is_cell_fixed(node, items->entries[idx].cell_idx)
		&& is_valid_value(node, items->entries[idx].cell_idx,
			items->entries[idx].cell_val);
	work_micro_end(&node->solver->work, WORK_COMPACT_CHECK);
	return (keep);
}

static void	move_cache_entry(t_work_state *work, t_order_items *items,
			int target, int source)
{
	work_micro_begin(work, WORK_COMPACT_MOVE);
	work_add(work, WORK_COMPACT_MOVE, 1);
	items->entries[target] = items->entries[source];
	items->meta[target] = items->meta[source];
	work_micro_end(work, WORK_COMPACT_MOVE);
}

void	compact_cache_entries(t_node_state *node, t_node_order *cache)
{
	int	read_idx;
	int	write_idx;

	write_idx = 0;
	read_idx = 0;
	while (read_idx < cache->items.count)
	{
		if (cache_entry_valid(node, &cache->items, read_idx))
		{
			if (write_idx != read_idx)
				move_cache_entry(&node->solver->work, &cache->items,
					write_idx, read_idx);
			write_idx++;
		}
		read_idx++;
	}
	cache->items.count = write_idx;
}
