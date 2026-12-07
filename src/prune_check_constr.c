/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_check_constr.c                               :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/18 16:17:00 by towang            #+#    #+#             */
/*   Updated: 2026/06/21 19:15:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "prune_check_constr.h"
#include "constraint_selection.h"
#include "check_node_validity.h"
#include "pruning_schedule.h"

static int	do_prop(t_solver_state *puzzle, int *clues, int *grid, int *rev)
{
	t_prune_args	args;
	int				changed;

	changed = 0;
	args.solver = puzzle;
	args.state = puzzle->cur_node;
	args.size = puzzle->cur_node->size;
	if (run_propagate(&args, clues[0], grid))
		changed = 1;
	if (puzzle->cur_node->domain.is_invalid)
		return (changed);
	if (run_propagate(&args, clues[1], rev))
		changed = 1;
	return (changed);
}

/*
** Runs the visibility DP on a line whose entropy passes the limits. Every
** run restarts the propagation method's clock on the line, whether it came
** from the method itself or from a validity check.
*/
int	process_constraint(t_solver_state *puzzle, int idx, int size,
		const t_constr_limits *limits)
{
	int				grid_indices[MAX_SIZE];
	int				rev_indices[MAX_SIZE];
	int				clues[2];

	if (!check_ratios(puzzle, idx, size, limits))
		return (0);
	mark_line_run(puzzle->cur_node, PRUNE_CONSTR, idx);
	set_active_constraint(puzzle, idx);
	clues[0] = puzzle->constr_bounds.cur_c_pair.fwd_val;
	clues[1] = puzzle->constr_bounds.cur_c_pair.bwd_val;
	copy_indices(puzzle, grid_indices, rev_indices, size);
	return (do_prop(puzzle, clues, grid_indices, rev_indices));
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
	puzzle->cur_node->dirty_lines |= lines;
	propagate_dirty_lines(puzzle, mode);
}
