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

static void	init_node_grid(t_node_state *node, int size);
static void	init_root_search_state(t_node_state *node, int size);
static void	init_root_pruning_state(t_node_state *node);

void	init_root_node(t_node_state *root_node, int size)
{
	init_root_search_state(root_node, size);
	init_root_pruning_state(root_node);
	init_node_grid(root_node, size);
}

static void	init_root_search_state(t_node_state *node, int size)
{
	node->size = size;
	node->domain.is_complete = 0;
	node->domain.is_invalid = 0;
	node->domain.exact_lines = 0;
	node->tree.depth = 0;
	node->domain.num_unset = size * size;
	node->domain.remaining_entropy = 0;
	init_root_search_policy(node);
}

/*
** Visibility propagation is due on every line at the root: its marks (the
** global one and the lines') start far above any entropy.
** The value probes' clocks start at the empty grid once its entropy is
** known (init_puzzle_entropy).
*/
static void	init_root_pruning_state(t_node_state *node)
{
	int	line;

	node->sched_marks.dp_global = SCHED_MARK_UNSET;
	line = -1;
	while (++line < MAX_N_CONSTR_PAIRS)
		node->sched_marks.dp_line[line] = SCHED_MARK_UNSET;
	node->dirty_lines = 0;
}

static void	init_node_grid(t_node_state *node, int size)
{
	int		idx;
	int		line;

	clear_fixed_cells(node);
	idx = -1;
	while (++idx < size * size)
	{
		work_micro_begin(&node->solver->work, WORK_SETUP_CELL);
		node->domain.valid_val_bmps[idx] = (1 << size) - 1;
		work_add(&node->solver->work, WORK_SETUP_CELL, 1);
		work_micro_end(&node->solver->work, WORK_SETUP_CELL);
	}
	line = -1;
	while (++line < 2 * size)
	{
		idx = -1;
		while (++idx < size)
			node->domain.constrs.positions[line][idx] = (1 << size) - 1;
	}
}
