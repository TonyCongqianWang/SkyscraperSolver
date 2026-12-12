/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   push_dirty_constraints.c                           :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/07 02:22:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/07 02:22:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "push_dirty_constraints.h"
#include "work_instrumentation.h"

/*
** Lines with an assignment since the last visibility check, one bit per
** line; lines without clues are never queued.
*/
static void	push_line(t_node_state *state, int line)
{
	t_constraint_pair	*pair;

	pair = &state->solver->run.constraint_pairs[line];
	if ((pair->fwd_val == 0 && pair->bwd_val == 0)
		|| (state->dirty_lines & (1u << line)))
		return ;
	work_add(&state->solver->work, WORK_DIRTY_CONSTRAINT_ENQUEUE, 1);
	state->dirty_lines |= 1u << line;
}

void	push_dirty_constraints(t_node_state *state, int cell_idx)
{
	push_line(state, state->solver->run.grid_constr_map[cell_idx][0]);
	push_line(state, state->solver->run.grid_constr_map[cell_idx][1]);
}
