/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   grid_interface.c                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/06 16:44:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/06 16:44:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "grid_interface.h"
#include "grid_manipulation.h"
#include "singles_queue.h"
#include "check_node_validity.h"
#include "fixed_cells.h"

/*
** Domain propagation: applies every update, then places the Latin singles
** they created. Assigning a cell its current value is a no-op; any other
** value of an assigned cell invalidates the node.
*/
void	update_domains(t_node_state *node, t_grid_op op,
			const t_grid_update *updates, int count)
{
	int	i;
	int	cell;

	i = -1;
	while (++i < count && !node->domain.is_invalid)
	{
		cell = updates[i].cell_idx;
		if (op == GRID_REMOVE)
			remove_value(node, cell, updates[i].val);
		else if (get_cell_value(node, cell) != updates[i].val)
			assign_value(node, cell, updates[i].val);
	}
	drain_singles(node);
}

/*
** Domain propagation followed by the node's validity check, which may
** propagate visibility on the lines that gained assignments.
*/
int	update_grid(t_solver_state *puzzle, t_grid_op op,
		const t_grid_update *updates, int count)
{
	update_domains(puzzle->run.cur_node, op, updates, count);
	return (check_node_validity(puzzle));
}

int	set_cell_val(t_solver_state *puzzle, int cell_idx, int val)
{
	t_grid_update	update;

	update.cell_idx = cell_idx;
	update.val = val;
	return (update_grid(puzzle, GRID_ASSIGN, &update, 1));
}

int	set_cell_invalid(t_solver_state *puzzle, int cell_idx, int val)
{
	t_grid_update	update;

	update.cell_idx = cell_idx;
	update.val = val;
	return (update_grid(puzzle, GRID_REMOVE, &update, 1));
}
