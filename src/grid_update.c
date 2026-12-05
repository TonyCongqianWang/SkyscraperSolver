/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   grid_update.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/30 19:48:43 by towang            #+#    #+#             */
/*   Updated: 2025/01/31 00:17:45 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "grid_availability.h"
#include "grid_manipulation.h"
#include "cell_bounds.h"
#include "line_masks.h"

static void	set_valid_val_cell(t_node_state *state, int cell_idx)
{
	short	cell_lb;
	short	cell_ub;

	get_cell_bounds(state, cell_idx, &cell_lb, &cell_ub);
	set_grid_val_internal(state, cell_idx, cell_lb, 1);
}

/*
** Hidden single: visit the live positions of val in the line in the same
** cyclic order as a full line scan from start, re-reading the mask after
** every assignment. Positions without the bit were no-ops in that scan.
*/
static void	place_hidden_single(t_node_state *state, int line, int start,
				int val)
{
	int	todo;
	int	pos;
	int	cell;

	todo = ((1 << state->size) - 1) & ~(1 << start);
	pos = next_cyclic_pos(state->domain.constrs.positions[line][val - 1]
			& todo, start);
	while (pos >= 0)
	{
		todo &= ~(1 << pos);
		cell = line_cell_idx(line, pos, state->size);
		if (is_cell_empty(state, cell) && is_valid_value(state, cell, val))
			set_grid_val_internal(state, cell, val, 1);
		pos = next_cyclic_pos(state->domain.constrs.positions[line][val - 1]
				& todo, start);
	}
}

void	decrement_constr_num_valids(t_node_state *state, int cell_idx, int val)
{
	int	col;
	int	row;
	int	num_valids_col;
	int	num_valids_row;

	col = state->solver->grid_constr_map[cell_idx][0];
	row = state->solver->grid_constr_map[cell_idx][1];
	num_valids_col = remove_line_position(state, col,
			cell_idx / state->size, val);
	num_valids_row = remove_line_position(state, row,
			cell_idx % state->size, val);
	if (num_valids_col == 0 || num_valids_row == 0)
		state->domain.is_invalid = 1;
	if (num_valids_col == 1 && !state->domain.is_invalid)
		place_hidden_single(state, col, cell_idx / state->size, val);
	if (num_valids_row == 1 && !state->domain.is_invalid)
		place_hidden_single(state, row, cell_idx % state->size, val);
}

/* num_valids_cell: values left in the cell after a removal. */
void	decrement_cell_num_valids(t_node_state *state, int idx,
			int num_valids_cell)
{
	if (num_valids_cell == 0)
		state->domain.is_invalid = 1;
	else if (num_valids_cell == 1
		&& is_cell_empty(state, idx)
		&& !state->domain.is_invalid)
	{
		set_valid_val_cell(state, idx);
	}
}
