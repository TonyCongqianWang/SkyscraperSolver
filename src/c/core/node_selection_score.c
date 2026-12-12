/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection_score.c                             :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/09 16:48:00 by towang            #+#    #+#             */
/*   Updated: 2026/06/09 16:48:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "node_selection_score.h"
#include "params_math.h"
#include "params_config.h"

static void	get_clamped_splits(t_node_state *node, double *s0, double *s1)
{
	const t_solver_params	*p;

	p = solver_params(node->solver);
	*s0 = get_lookahead_score_weight_split0(p, node->solver->run.size);
	*s1 = get_lookahead_score_weight_split1(p, node->solver->run.size);
	if (*s0 < 0.0)
		*s0 = 0.0;
	if (*s1 < *s0)
		*s1 = *s0;
	if (*s1 > 1.0)
		*s1 = 1.0;
}

static void	get_normalized_entropies(t_node_state *node,
				t_transition_meta *meta, double *e_pos, double *e_neg)
{
	double	max_e;

	max_e = (double)node->solver->run.max_entropy;
	if (max_e <= 0.0)
	{
		*e_pos = 0.0;
		*e_neg = 0.0;
		return ;
	}
	*e_pos = (double)node->domain.remaining_entropy / max_e;
	*e_neg = *e_pos;
	if (meta->drop_pos >= 0)
		*e_pos -= (double)meta->drop_pos / max_e;
	if (meta->drop_neg >= 0)
		*e_neg -= (double)meta->drop_neg / max_e;
	if (*e_pos < 0.0)
		*e_pos = 0.0;
	if (*e_neg < 0.0)
		*e_neg = 0.0;
}

/*
** Lookahead observations keep their full weight until a later D1 probe
** overwrites them or their candidate disappears. Before the first D1 run of
** this order, no candidate gets a lookahead bonus.
*/
double	calculate_blended_score(t_node_state *node,
			t_node_order *cache, int idx)
{
	double	s0;
	double	s1;
	double	e_pos;
	double	e_neg;
	double	weight;

	if (cache->state.lookahead_build_entropy < 0)
		return (cache->items.meta[idx].cached_br_score);
	get_clamped_splits(node, &s0, &s1);
	get_normalized_entropies(node, &cache->items.meta[idx], &e_pos, &e_neg);
	work_add(&node->solver->work, WORK_LOOKAHEAD_BLEND, 1);
	weight = get_lookahead_entropy_weight(solver_params(node->solver),
			node->solver->run.size);
	return (weight
		* (1.0 - (s0 * e_pos + (1.0 - s1) * e_neg + (s1 - s0) * e_pos
				* e_neg)) + cache->items.meta[idx].cached_br_score);
}

void	recalculate_cache_scores(t_node_state *node, t_node_order *cache)
{
	int		i;
	double	score;

	i = 0;
	while (i < cache->items.count)
	{
		work_add(&node->solver->work, WORK_RESCORE_SCAN, 1);
		score = calculate_blended_score(node, cache, i);
		if (score != cache->items.entries[i].score)
			cache->state.order_dirty = 1;
		cache->items.entries[i].score = score;
		i++;
	}
}
