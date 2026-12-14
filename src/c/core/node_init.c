/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_init.c                                        :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/20 18:20:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/20 18:20:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "node_init.h"
#include "search_context.h"
#include "fixed_cells.h"
#include <stddef.h>

static void	init_node_grid(t_node_state *node, int size);
static void	init_root_search_state(t_node_state *node, int size);
static void	init_root_pruning_state(t_node_state *node);
static void	init_root_selection_state(t_node_state *node);

void	init_root_node(t_node_state *root_node, int size)
{
	init_root_search_state(root_node, size);
	init_root_pruning_state(root_node);
	init_root_selection_state(root_node);
	init_node_grid(root_node, size);
}

static void	init_root_search_state(t_node_state *node, int size)
{
	node->size = size;
	node->domain.is_complete = 0;
	node->domain.is_invalid = 0;
	node->tree.lookahead_depth = 0;
	node->tree.neg_lookahead_depth = 0;
	node->tree.depth = 0;
	node->tree.unbounded_depth = 0;
	node->domain.num_unset = size * size;
	node->domain.remaining_entropy = 0;
	init_root_search_policy(node);
}

/*
** No method ran on any line yet. Visibility propagation is due on every
** line at the root: its global marks start far above any potential. The
** lookahead's marks start at the empty grid's entropy once that is known
** (init_puzzle_entropy): it waits for propagation to prune a line first.
*/
static void	init_root_pruning_state(t_node_state *node)
{
	int	method;
	int	line;

	method = -1;
	while (++method < PRUNE_METHOD_COUNT)
	{
		node->sched_marks.ran[method] = 0;
		line = -1;
		while (++line < MAX_N_CONSTR_PAIRS)
		{
			node->sched_marks.total[method][line] = SCHED_MARK_UNSET;
			node->sched_marks.line[method][line] = 0;
		}
	}
	node->dirty_lines = 0;
}

static void	init_root_selection_state(t_node_state *node)
{
	node->lookahead_ctx = NULL;
	node->order_cache = &node->solver->order_stack.orders[0];
}

static void	init_node_grid(t_node_state *node, int size)
{
	int		idx;

	clear_fixed_cells(node);
	idx = 0;
	while (idx < size * size)
	{
		work_micro_begin(&node->solver->work, WORK_SETUP_CELL);
		node->domain.valid_val_bmps[idx] = (1 << size) - 1;
		work_add(&node->solver->work, WORK_SETUP_CELL, 1);
		work_micro_end(&node->solver->work, WORK_SETUP_CELL);
		idx++;
	}
}
