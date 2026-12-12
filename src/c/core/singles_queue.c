/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   singles_queue.c                                    :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/06 16:44:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/06 16:44:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include <assert.h>
#include "singles_queue.h"
#include "grid_manipulation.h"
#include "line_masks.h"
#include "fixed_cells.h"
#include "bit_ops.h"

/*
** Pending naked and hidden singles. Items below MAX_CELL_COUNT are cells,
** the others line digits (line * MAX_SIZE + digit). An item is queued when
** its count drops from two to one; counts only fall within one grid
** operation, so every item is queued at most once and the queue holds at
** most MAX_CELL_COUNT + MAX_N_CONSTR_PAIRS * MAX_SIZE items. The bound
** relies on the drain contract stated in grid_manipulation.h.
*/
void	push_single(t_solver_state *solver, int item)
{
	assert(solver->run.pending_count < MAX_PENDING_SINGLES);
	solver->run.pending_singles[solver->run.pending_count++] = (short)item;
}

static void	place_cell_single(t_node_state *state, int cell)
{
	int	mask;

	if (is_cell_fixed(state, cell))
		return ;
	mask = state->domain.valid_val_bmps[cell];
	if (bit_count(mask) == 1)
		assign_value(state, cell, lowest_bit_idx(mask) + 1);
}

static void	place_line_single(t_node_state *state, int item)
{
	int	line;
	int	digit;
	int	mask;
	int	cell;

	line = item / MAX_SIZE;
	digit = item % MAX_SIZE;
	mask = state->domain.constrs.positions[line][digit];
	if (bit_count(mask) != 1)
		return ;
	cell = line_cell_idx(line, lowest_bit_idx(mask), state->size);
	if (!is_cell_fixed(state, cell))
		assign_value(state, cell, digit + 1);
}

/*
** Places queued singles, last queued first, until none is left or the
** domain is invalid. The queue is always empty afterwards.
*/
void	drain_singles(t_node_state *state)
{
	t_solver_state	*solver;
	int				item;

	solver = state->solver;
	while (solver->run.pending_count > 0 && !state->domain.is_invalid)
	{
		item = solver->run.pending_singles[--solver->run.pending_count];
		if (item < MAX_CELL_COUNT)
			place_cell_single(state, item);
		else
			place_line_single(state, item - MAX_CELL_COUNT);
	}
	solver->run.pending_count = 0;
}
