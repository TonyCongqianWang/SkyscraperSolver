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
#include "singles_queue.h"
#include "push_dirty_constraints.h"

/*
** Places val without draining the singles it creates. The value must still
** be admissible; the cell keeps only val and every line peer loses it.
*/
void	assign_value(t_node_state *state, int cell_idx, int val)
{
	if (state->domain.vals[cell_idx] != 0
		|| !is_valid_value(state, cell_idx, val))
	{
		state->domain.is_invalid = 1;
		return ;
	}
	work_add(WORK_ASSIGNMENT, 1);
	state->domain.vals[cell_idx] = val;
	state->rows_changed_since_prune |= (1 << (cell_idx / state->size));
	state->cols_changed_since_prune |= (1 << (cell_idx % state->size));
	state->domain.num_unset--;
	state->last_set_idx = cell_idx;
	if (state->domain.num_unset == 0)
		state->domain.is_complete = 1;
	drop_other_values(state, cell_idx, val);
	drop_line_peers(state, cell_idx % state->size, cell_idx / state->size,
		val);
	drop_line_peers(state, state->size + cell_idx / state->size,
		cell_idx % state->size, val);
	if (!state->domain.is_invalid)
		push_dirty_constraints(state, cell_idx);
}

/*
** Removes val without draining. Removing the value of an assigned cell
** empties its domain and invalidates the node.
*/
void	remove_value(t_node_state *state, int cell_idx, int val)
{
	work_add(WORK_DOMAIN_INVALIDATION_ATTEMPT, 1);
	if (state->domain.is_invalid
		|| !is_valid_value(state, cell_idx, val))
		return ;
	drop_cell_value(state, cell_idx, val);
	drop_line_position(state, cell_idx % state->size,
		cell_idx / state->size, val);
	drop_line_position(state, state->size + cell_idx / state->size,
		cell_idx % state->size, val);
}

void	set_grid_val_internal(t_node_state *state, int cell_idx, int val)
{
	assign_value(state, cell_idx, val);
	drain_singles(state);
}

void	set_value_invalid_internal(t_node_state *state, int cell_idx, int val)
{
	remove_value(state, cell_idx, val);
	drain_singles(state);
}
