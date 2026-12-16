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
#include "node_selection_forcing.h"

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

/* Base score plus the line term and, when on, the forcing term. */
static void	score_entry(t_node_state *node, t_node_transition *entry,
				const double *terms, const t_forcing_counts *fc)
{
	score_transition_strat(node, entry);
	entry->score += terms[entry->cell_idx % node->size]
		+ terms[node->size + entry->cell_idx / node->size];
	if (fc)
		entry->score += forcing_term(node, fc, entry->cell_idx,
				entry->cell_val);
}

/* Rescores the entries still valid, line and forcing terms included. */
void	rescore_cache_entries(t_node_state *node, t_node_order *cache)
{
	t_node_transition	entry;
	double				terms[MAX_N_CONSTR_PAIRS];
	t_forcing_counts	fc;
	t_forcing_counts	*active;
	int					i;

	line_terms(node, terms);
	active = (t_forcing_counts *)0;
	if (init_forcing_counts(node, &fc))
		active = &fc;
	i = -1;
	while (++i < cache->items.count)
	{
		entry = cache->items.entries[i];
		if (!is_cell_fixed(node, entry.cell_idx)
			&& is_valid_value(node, entry.cell_idx, entry.cell_val))
		{
			score_entry(node, &entry, terms, active);
			if (entry.score != cache->items.entries[i].score)
				cache->state.order_dirty = 1;
			cache->items.entries[i] = entry;
		}
	}
}
