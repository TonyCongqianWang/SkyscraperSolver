/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection_cache_sort.c                        :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/30 17:40:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/30 17:40:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "node_selection_eval.h"

/*
** Whether key goes before entry: a better score, or an equal score with
** less entropy left in the transition's row and column.
*/
static int	transition_needs_shift(t_work_state *work,
			t_node_transition *entry, t_node_transition *key,
			t_selection_criterion criterion)
{
	int	result;

	work_micro_begin(work, WORK_TRANSITION_COMPARE);
	result = (criterion == SELECT_MAX && entry->score < key->score)
		|| (criterion == SELECT_MIN && entry->score > key->score)
		|| (entry->score == key->score
			&& entry->line_entropy > key->line_entropy);
	work_micro_end(work, WORK_TRANSITION_COMPARE);
	return (result);
}

/* Inserts entry i into the sorted entries before it. */
static void	insert_entry(t_work_state *work, t_order_items *items, int i,
			t_selection_criterion criterion)
{
	t_node_transition	key_entry;
	int					j;

	key_entry = items->entries[i];
	j = i - 1;
	while (j >= 0 && transition_needs_shift(work, &items->entries[j],
			&key_entry, criterion))
	{
		work_sort_shift(work, WORK_TRANSITION_COMPARE, WORK_TRANSITION_SHIFT);
		work_micro_begin(work, WORK_TRANSITION_SHIFT);
		items->entries[j + 1] = items->entries[j];
		work_micro_end(work, WORK_TRANSITION_SHIFT);
		j--;
	}
	work_add(work, WORK_TRANSITION_COMPARE, j >= 0);
	items->entries[j + 1] = key_entry;
}

void	sort_node_order_meta(t_work_state *work, t_order_items *items,
			t_selection_criterion criterion)
{
	int	i;

	i = 0;
	while (++i < items->count)
		insert_entry(work, items, i, criterion);
}

void	sort_cached_orders(t_node_state *node, t_node_order *cache,
			t_selection_criterion criterion)
{
	if (cache->state.order_dirty || cache->state.order_criterion != criterion)
	{
		if (cache->items.count > 1)
			sort_node_order_meta(&node->solver->work, &cache->items,
				criterion);
		cache->state.order_dirty = 0;
		cache->state.order_criterion = criterion;
	}
}
