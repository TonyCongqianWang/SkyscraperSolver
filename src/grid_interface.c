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

const t_check_mode	g_check_none = {
	0, 0, 0, 0.0, {0.35, 0.70, 0}};
const t_check_mode	g_check_constr = {
	1, 0, 0, 0.0, {0.35, 0.70, 0}};

int	set_cell_val(t_solver_state *puzzle, int cell_idx, int val,
		t_check_mode mode)
{
	set_grid_val_internal(puzzle->cur_node, cell_idx, val);
	if (mode.run_constr)
		return (check_node_validity(puzzle, mode));
	return (!puzzle->cur_node->domain.is_invalid);
}

int	set_cell_invalid(t_solver_state *puzzle, int cell_idx, int val,
		t_check_mode mode)
{
	set_value_invalid_internal(puzzle->cur_node, cell_idx, val);
	if (mode.run_constr)
		return (check_node_validity(puzzle, mode));
	return (!puzzle->cur_node->domain.is_invalid);
}

int	set_cell_vals_batch(t_solver_state *puzzle, const t_grid_update *updates,
		int count, t_check_mode mode)
{
	int	i;

	i = 0;
	while (i < count && !puzzle->cur_node->domain.is_invalid)
	{
		if (puzzle->cur_node->domain.vals[updates[i].cell_idx] == 0)
			assign_value(puzzle->cur_node, updates[i].cell_idx,
				updates[i].val);
		else if (puzzle->cur_node->domain.vals[updates[i].cell_idx]
			!= updates[i].val)
			puzzle->cur_node->domain.is_invalid = 1;
		i++;
	}
	drain_singles(puzzle->cur_node);
	if (mode.run_constr)
		return (check_node_validity(puzzle, mode));
	return (!puzzle->cur_node->domain.is_invalid);
}

int	set_cells_invalid_batch(t_solver_state *puzzle,
		const t_grid_update *updates,
		int count, t_check_mode mode)
{
	int	i;

	i = 0;
	while (i < count && !puzzle->cur_node->domain.is_invalid)
	{
		remove_value(puzzle->cur_node, updates[i].cell_idx, updates[i].val);
		i++;
	}
	drain_singles(puzzle->cur_node);
	if (mode.run_constr)
		return (check_node_validity(puzzle, mode));
	return (!puzzle->cur_node->domain.is_invalid);
}
