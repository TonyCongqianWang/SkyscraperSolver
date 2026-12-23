/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   grid_manipulation.c                                :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:53 by towang            #+#    #+#             */
/*   Updated: 2025/01/30 23:02:06 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "grid_manipulation.h"
#include "grid_availability.h"
#include "grid_update.h"
#include "push_dirty_constraints.h"
#include "fixed_cells.h"

/*
** Places val without draining the singles it creates. The value must still
** be admissible; the cell keeps only val and every line peer loses it.
*/
void	assign_value(t_node_state *state, int cell_idx, int val)
{
	const int	*lines;

	if (is_cell_fixed(state, cell_idx)
		|| !is_valid_value(state, cell_idx, val))
	{
		state->domain.is_invalid = 1;
		return ;
	}
	work_add(&state->solver->work, WORK_ASSIGNMENT, 1);
	mark_cell_fixed(state, cell_idx);
	state->domain.num_unset--;
	if (state->domain.num_unset == 0)
		state->domain.is_complete = 1;
	drop_other_values(state, cell_idx, val);
	lines = state->solver->tables.cell_lines[cell_idx];
	drop_line_peers(state, lines[0], lines[1] - state->size, val);
	drop_line_peers(state, lines[1], lines[0], val);
	if (!state->domain.is_invalid)
		push_dirty_constraints(state, cell_idx);
}

/*
** Removes val without draining. Removing the value of an assigned cell
** empties its domain and invalidates the node.
*/
void	remove_value(t_node_state *state, int cell_idx, int val)
{
	const int	*lines;

	work_add(&state->solver->work, WORK_DOMAIN_INVALIDATION_ATTEMPT, 1);
	if (state->domain.is_invalid
		|| !is_valid_value(state, cell_idx, val))
		return ;
	drop_cell_value(state, cell_idx, val);
	lines = state->solver->tables.cell_lines[cell_idx];
	drop_line_position(state, lines[0], lines[1] - state->size, val);
	drop_line_position(state, lines[1], lines[0], val);
}
