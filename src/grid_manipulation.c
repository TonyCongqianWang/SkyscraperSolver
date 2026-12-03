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
#include "cell_bounds.h"
#include "grid_availability.h"
#include "check_node_validity.h"
#include "push_dirty_constraints.h"
#include "entropy.h"
#include "line_masks.h"

static void	update_availability(t_node_state *state, int cell_idx, int val);

/*
** An assignment must still be admissible: line masks only visit positions
** whose digit is live, so an inadmissible value could not be detected later
** by a peer in the same line as the former full line scans happened to do.
*/
void	set_grid_val_internal(t_node_state *state, int cell_idx, int val,
			int check)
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
	(void)check;
	state->domain.num_unset--;
	state->last_set_idx = cell_idx;
	update_availability(state, cell_idx, val);
	if (state->domain.num_unset == 0)
		state->domain.is_complete = 1;
	if (!state->domain.is_invalid)
		push_dirty_constraints(state, cell_idx);
}

void	set_value_invalid_internal(t_node_state *state, int cell_idx, int val)
{
	int	old_cell_count;

	work_add(WORK_DOMAIN_INVALIDATION_ATTEMPT, 1);
	if (state->domain.is_invalid)
		return ;
	if (state->domain.vals[cell_idx] == val)
		state->domain.is_invalid = 1;
	if (is_valid_value(state, cell_idx, val))
	{
		work_add(WORK_DOMAIN_INVALIDATION, 1);
		old_cell_count = state->domain.num_cell_vals[cell_idx];
		state->domain.remaining_entropy -= entropy_delta_cell(old_cell_count,
				state->size);
		state->domain.valid_val_bmps[cell_idx] &= ~(1 << (val - 1));
		update_cell_bounds(state, cell_idx);
		decrement_cell_num_valids(state, cell_idx);
		decrement_constr_num_valids(state, cell_idx, val);
		state->rows_invalid_since_prune |= (1 << (cell_idx / state->size));
		state->cols_invalid_since_prune |= (1 << (cell_idx % state->size));
	}
}

/*
** Invalidate val at every other live position of the line, in the cyclic
** order of the former full scan from start. Positions whose bit is already
** clear were no-ops; the mask is re-read after each recursive update.
*/
static void	invalidate_in_line(t_node_state *state, int line, int start,
				int val)
{
	int	todo;
	int	pos;

	todo = ((1 << state->size) - 1) & ~(1 << start);
	while (!state->domain.is_invalid)
	{
		pos = next_cyclic_pos(state->domain.constrs.positions[line][val - 1]
				& todo, start);
		if (pos < 0)
			return ;
		todo &= ~(1 << pos);
		set_value_invalid_internal(state,
			line_cell_idx(line, pos, state->size), val);
	}
}

/* Remove the other digits of the cell in cyclic order after val. */
static void	update_availability(t_node_state *state, int cell_idx, int val)
{
	int	todo;
	int	digit;

	todo = ((1 << state->size) - 1) & ~(1 << (val - 1));
	while (!state->domain.is_invalid)
	{
		digit = next_cyclic_pos(state->domain.valid_val_bmps[cell_idx]
				& todo, val - 1);
		if (digit < 0)
			break ;
		todo &= ~(1 << digit);
		set_value_invalid_internal(state, cell_idx, digit + 1);
	}
	invalidate_in_line(state, cell_idx % state->size,
		cell_idx / state->size, val);
	invalidate_in_line(state, state->size + cell_idx / state->size,
		cell_idx % state->size, val);
}
