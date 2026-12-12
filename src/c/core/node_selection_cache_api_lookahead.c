/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection_cache_api_lookahead.c               :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/24 22:50:00 by towang            #+#    #+#             */
/*   Updated: 2026/06/24 22:50:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "node_selection_cache.h"
#include "lookahead_marks.h"
#include "node_selection_eval.h"
#include "grid_availability.h"
#include "fixed_cells.h"

static int	is_cell_scheduled(const t_node_state *node, int cell_idx)
{
	unsigned int	lines;

	lines = node->lookahead_ctx->lines;
	return (((lines >> (cell_idx % node->size))
			| (lines >> (node->size + cell_idx / node->size))) & 1u);
}

static int	scan_lookahead(t_solver_state *puzzle, t_node_transition *next)
{
	t_node_state		*node;
	int					cell_idx;
	t_node_transition	entry;

	node = puzzle->run.cur_node;
	while (node->lookahead_ctx->curr_index < node->order_cache->items.count)
	{
		work_add(&puzzle->work, WORK_LOOKAHEAD_SCAN, 1);
		entry = node->order_cache->items.entries[
			node->lookahead_ctx->curr_index];
		cell_idx = entry.cell_idx;
		if (!is_cell_fixed(node, cell_idx) && is_cell_scheduled(node, cell_idx)
			&& is_valid_value(node, cell_idx, entry.cell_val)
			&& !is_lookahead_assignment_marked(node->lookahead_ctx, entry))
		{
			*next = entry;
			return (1);
		}
		node->lookahead_ctx->curr_index++;
	}
	return (0);
}

static int	find_resume_index(t_node_state *node, t_node_transition *next)
{
	const t_node_order	*cache;
	int					i;

	cache = node->order_cache;
	i = 0;
	while (i < cache->items.count)
	{
		work_add(&node->solver->work, WORK_RESUME_SCAN, 1);
		if (cache->items.entries[i].cell_idx == next->cell_idx
			&& cache->items.entries[i].cell_val == next->cell_val)
			return (i);
		i++;
	}
	return (-1);
}

static void	update_resume_index(t_node_state *node, t_node_transition *next)
{
	int	i;

	i = node->lookahead_ctx->curr_index;
	if (i >= 0 && i < node->order_cache->items.count
		&& node->order_cache->items.entries[i].cell_idx == next->cell_idx
		&& node->order_cache->items.entries[i].cell_val == next->cell_val)
		node->lookahead_ctx->curr_index = i + 1;
	else
		node->lookahead_ctx->curr_index
			= find_resume_index(node, next) + 1;
}

int	get_next_lookahead(t_solver_state *puzzle, t_node_transition *next)
{
	if (next->cell_idx >= 0)
		update_resume_index(puzzle->run.cur_node, next);
	else
		puzzle->run.cur_node->lookahead_ctx->curr_index = 0;
	return (scan_lookahead(puzzle, next));
}
