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
#include "params_math.h"
#include "params_config.h"

/*
** Line term of the selection score: the entropy left in the transition's
** row and column, normalized to [0, 1] by its value on an empty grid, so a
** transition in more constrained lines scores up to weight more. With the
** weight at 0, or no entropy to normalize by (size 1), every term is 0 and
** the lines are not scanned.
*/
static void	line_terms(t_node_state *node, double terms[MAX_N_CONSTR_PAIRS])
{
	double	weight;
	double	norm;
	int		i;

	weight = get_sel_line_entropy_weight(solver_params(node->solver),
			node->size);
	norm = 2.0 * node->size
		* node->solver->run.constr_entropy_cum[node->size];
	i = -1;
	while (++i < 2 * node->size)
	{
		terms[i] = 0.0;
		if (weight != 0.0 && norm > 0.0)
			terms[i] = 0.5 * weight - weight * line_entropy(node, i) / norm;
	}
}

/* Rescores the entries still valid, line term included. */
void	rescore_cache_entries(t_node_state *node, t_node_order *cache)
{
	t_node_transition	entry;
	double				terms[MAX_N_CONSTR_PAIRS];
	int					i;

	line_terms(node, terms);
	i = -1;
	while (++i < cache->items.count)
	{
		entry = cache->items.entries[i];
		if (!is_cell_fixed(node, entry.cell_idx)
			&& is_valid_value(node, entry.cell_idx, entry.cell_val))
		{
			score_transition_strat(node, &entry);
			entry.score += terms[entry.cell_idx % node->size]
				+ terms[node->size + entry.cell_idx / node->size];
			if (entry.score != cache->items.entries[i].score)
				cache->state.order_dirty = 1;
			cache->items.entries[i] = entry;
		}
	}
}
