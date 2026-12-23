/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection.c                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:42 by towang            #+#    #+#             */
/*   Updated: 2026/06/10 11:03:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "node_selection.h"
#include "bit_ops.h"
#include "fixed_cells.h"
#include "work_instrumentation.h"
#include <limits.h>

void	init_node_transition(t_node_transition *tr)
{
	tr->cell_idx = -1;
	tr->cell_val = 1;
}

/*
** The valid transition with the highest score. Ties go to the cell closer
** to the edge (cell_distance.c), then to the higher value.
*/
static int	select_branch(t_solver_state *puzzle, t_node_transition *next)
{
	const t_node_state	*node;
	t_line_scores		lines;
	int					best;
	int					score;
	int					i;

	node = puzzle->run.cur_node;
	score_lines(node, &lines);
	init_node_transition(next);
	best = INT_MIN;
	i = -1;
	while (++i < puzzle->run.squared_size)
	{
		if (is_cell_fixed(node, puzzle->tables.cell_order[i]))
			continue ;
		work_add(&puzzle->work, WORK_BASE_SCORE, 1);
		score = score_cell(node, &lines, puzzle->tables.cell_order[i]);
		if (score <= best)
			continue ;
		best = score;
		next->cell_idx = puzzle->tables.cell_order[i];
	}
	if (next->cell_idx >= 0)
		next->cell_val = best_value(node, &lines, next->cell_idx);
	return (next->cell_idx >= 0);
}

int	try_select_transition(t_solver_state *puzzle, t_node_transition *next)
{
	t_node_state	*node;

	node = puzzle->run.cur_node;
	if (node->domain.is_complete || node->domain.is_invalid)
		return (0);
	return (select_branch(puzzle, next));
}
