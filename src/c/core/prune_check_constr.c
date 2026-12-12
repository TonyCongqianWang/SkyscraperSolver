/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_check_constr.c                               :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/18 16:17:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/08 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "prune_check_constr.h"
#include "constraint_selection.h"
#include "check_node_validity.h"
#include "pruning_schedule.h"

/*
** Exact line propagation on a line whose entropy passes the limits: every
** candidate that no permutation of the line supports, under its position
** masks and both clues together, is removed; a line without any such
** permutation invalidates the node. The workspace is the solver's. A line
** without clues is skipped, as the singles propagation already enforces
** all-different. Every run restarts the propagation method's clock on the
** line, whether it came from the method itself or from a validity check.
*/
int	process_constraint(t_solver_state *puzzle, int idx, int size,
		const t_constr_limits *limits)
{
	int				cells[MAX_SIZE];
	int				clues[2];
	t_line_support	*ls;

	if (!check_ratios(puzzle, idx, size, limits))
		return (0);
	mark_line_run(puzzle->run.cur_node, PRUNE_CONSTR, idx);
	set_active_constraint(puzzle, idx);
	clues[0] = puzzle->run.constr_bounds.cur_c_pair.fwd_val;
	clues[1] = puzzle->run.constr_bounds.cur_c_pair.bwd_val;
	copy_indices(puzzle, cells, size);
	if (clues[0] == 0 && clues[1] == 0)
		return (0);
	ls = &puzzle->line_support;
	ls->work = &puzzle->work;
	if (!line_support_solve(ls,
			puzzle->run.cur_node->domain.constrs.positions[idx], size, clues))
	{
		puzzle->run.cur_node->domain.is_invalid = 1;
		return (1);
	}
	return (prune_unsupported(puzzle->run.cur_node, ls, cells));
}

/*
** Visibility propagation over the scheduled lines: they join the dirty
** lines and every round propagates, so lines gaining assignments meanwhile
** are propagated too, within the same limits, until no line is dirty.
*/
void	prune_check_constr(t_solver_state *puzzle, unsigned int lines,
			const t_constr_limits *limits)
{
	t_check_mode	mode;

	mode = g_check_constr;
	mode.run_prop = 1;
	mode.constr = *limits;
	puzzle->run.cur_node->dirty_lines |= lines;
	propagate_dirty_lines(puzzle, mode);
}
