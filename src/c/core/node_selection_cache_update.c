/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection_cache_helper.c                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/10 11:03:00 by towang            #+#    #+#             */
/*   Updated: 2026/06/21 18:50:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "node_selection_cache.h"
#include "grid_availability.h"
#include "fixed_cells.h"
#include "node_selection_score.h"
#include "node_selection_transition.h"

static void	add_transition(t_node_order *cache, int cv)
{
	t_node_transition	tr;
	int					c;
	int					v;

	init_node_transition(&tr);
	c = cv >> 8;
	v = cv & 0xFF;
	tr.cell_idx = c;
	tr.cell_val = v;
	cache->items.entries[cache->items.count] = tr;
	cache->items.meta[cache->items.count].cached_br_score = tr.score;
	cache->items.meta[cache->items.count].drop_pos = -1;
	cache->items.meta[cache->items.count].drop_neg = -1;
	cache->items.count++;
}

static void	collect_cell_entries(t_node_state *state,
			t_node_order *cache, int cell, int size)
{
	int	value;

	value = size;
	while (value >= 1)
	{
		work_micro_begin(&state->solver->work, WORK_CACHE_BUILD_CANDIDATE);
		work_add(&state->solver->work, WORK_CACHE_BUILD_CANDIDATE, 1);
		if (is_valid_value(state, cell, value))
			add_transition(cache, (cell << 8) | value);
		work_micro_end(&state->solver->work, WORK_CACHE_BUILD_CANDIDATE);
		value--;
	}
}

void	collect_cache_entries(t_solver_state *puzzle, t_node_order *cache,
			t_node_select_config *config)
{
	int				i;
	int				c;
	t_node_state	*state;

	(void)config;
	state = puzzle->run.cur_node;
	cache->items.count = 0;
	i = 0;
	while (i < puzzle->run.squared_size)
	{
		work_add(&puzzle->work, WORK_CACHE_BUILD_CELL_SCAN, 1);
		c = puzzle->run.cell_distance_order[i];
		if (!is_cell_fixed(state, c))
			collect_cell_entries(state, cache, c, puzzle->run.size);
		i++;
	}
}
