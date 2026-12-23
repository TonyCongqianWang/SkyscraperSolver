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
** Queues the lines of a cell that was assigned for the next visibility
** check; lines without clues are never queued.
*/
void	push_dirty_constraints(t_node_state *state, int cell_idx)
{
	const int		*lines;
	unsigned int	added;

	lines = state->solver->tables.cell_lines[cell_idx];
	added = ((1u << lines[0]) | (1u << lines[1]))
		& state->solver->run.clued_lines & ~state->dirty_lines;
	work_add(&state->solver->work, WORK_DIRTY_CONSTRAINT_ENQUEUE,
		((added >> lines[0]) & 1u) + ((added >> lines[1]) & 1u));
	state->dirty_lines |= added;
}
