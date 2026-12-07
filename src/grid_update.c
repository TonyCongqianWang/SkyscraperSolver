/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   grid_update.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/06 16:44:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/06 16:44:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"
#include "grid_update.h"
#include "singles_queue.h"
#include "line_masks.h"
#include "bit_ops.h"

/*
** Removal primitives. Each keeps one of the three synchronized views (cell
** domain, column and row position masks), charges the entropy of the
** removed candidate and queues a cell or line digit whose count dropped to
** one. Callers clear the matching bits of the other two views.
*/
void	drop_cell_value(t_node_state *state, int cell, int val)
{
	int	old_count;

	work_add(WORK_DOMAIN_INVALIDATION, 1);
	old_count = bit_count(state->domain.valid_val_bmps[cell]);
	state->domain.valid_val_bmps[cell] &= ~(1 << (val - 1));
	state->domain.remaining_entropy
		-= state->solver->cell_entropy_cum[old_count]
		- state->solver->cell_entropy_cum[old_count - 1];
	state->rows_invalid_since_prune |= (1 << (cell / state->size));
	state->cols_invalid_since_prune |= (1 << (cell % state->size));
	if (old_count == 1)
		state->domain.is_invalid = 1;
	else if (old_count == 2 && state->domain.vals[cell] == 0)
		push_single(state->solver, cell);
}

void	drop_line_position(t_node_state *state, int line, int pos, int val)
{
	t_u16	*mask;
	int		old_count;

	mask = &state->domain.constrs.positions[line][val - 1];
	old_count = bit_count(*mask);
	*mask &= ~(1 << pos);
	state->domain.remaining_entropy
		-= state->solver->constr_entropy_cum[old_count]
		- state->solver->constr_entropy_cum[old_count - 1];
	if (old_count == 1)
		state->domain.is_invalid = 1;
	else if (old_count == 2)
		push_single(state->solver,
			MAX_CELL_COUNT + line * MAX_SIZE + val - 1);
}

/*
** The assigned cell keeps only val: every other candidate leaves the cell
** at once and then its column and row position masks.
*/
void	drop_other_values(t_node_state *state, int cell, int val)
{
	int	others;
	int	digit;
	int	old_count;

	others = state->domain.valid_val_bmps[cell] & ~(1 << (val - 1));
	if (!others)
		return ;
	old_count = bit_count(state->domain.valid_val_bmps[cell]);
	work_add(WORK_DOMAIN_INVALIDATION, old_count - 1);
	state->domain.valid_val_bmps[cell] = 1 << (val - 1);
	state->domain.remaining_entropy
		-= state->solver->cell_entropy_cum[old_count]
		- state->solver->cell_entropy_cum[1];
	state->rows_invalid_since_prune |= (1 << (cell / state->size));
	state->cols_invalid_since_prune |= (1 << (cell % state->size));
	while (others && !state->domain.is_invalid)
	{
		digit = lowest_bit_idx(others) + 1;
		others &= others - 1;
		drop_line_position(state, cell % state->size, cell / state->size,
			digit);
		drop_line_position(state, state->size + cell / state->size,
			cell % state->size, digit);
	}
}

/*
** val is placed at pos of line: the line keeps only pos for val, and every
** peer loses val from its domain and from its perpendicular line.
*/
void	drop_line_peers(t_node_state *state, int line, int pos, int val)
{
	t_u16	*mask;
	int		peers;
	int		peer;
	int		old_count;

	mask = &state->domain.constrs.positions[line][val - 1];
	peers = *mask & ~(1 << pos);
	if (!peers)
		return ;
	old_count = bit_count(*mask);
	*mask = 1 << pos;
	state->domain.remaining_entropy
		-= state->solver->constr_entropy_cum[old_count]
		- state->solver->constr_entropy_cum[1];
	while (peers && !state->domain.is_invalid)
	{
		peer = lowest_bit_idx(peers);
		peers &= peers - 1;
		drop_cell_value(state, line_cell_idx(line, peer, state->size), val);
		if (line < state->size)
			drop_line_position(state, state->size + peer, line, val);
		else
			drop_line_position(state, peer, line - state->size, val);
	}
}
