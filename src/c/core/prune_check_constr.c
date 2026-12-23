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
#include "check_node_validity.h"
#include "pruning_schedule.h"

/* The line holds exactly the supported positions: its fixpoint. */
static int	is_line_exact(const t_node_state *node, int line,
				const t_line_support *ls)
{
	int	h;

	h = 0;
	while (++h <= ls->size)
		if (node->domain.constrs.positions[line][h - 1] != ls->supp[h])
			return (0);
	return (1);
}

/*
** Runs line support on a clued line and removes the
** unsupported candidates. A line without any valid permutation invalidates
** the node. Removals can force singles that reach back into the line, so it
** is at its fixpoint only if just the supported positions are left.
*/
static void	solve_line(t_solver_state *puzzle, int line)
{
	t_node_state				*node;
	const t_constraint_pair		*pair;
	t_line_support				*ls;
	int							clues[2];

	node = puzzle->run.cur_node;
	pair = &puzzle->run.constraint_pairs[line];
	clues[0] = pair->fwd_val;
	clues[1] = pair->bwd_val;
	ls = &puzzle->line_support;
	ls->work = &puzzle->work;
	if (!line_support_solve(ls, node->domain.constrs.positions[line],
			puzzle->run.size, clues))
	{
		node->domain.is_invalid = 1;
		return ;
	}
	if (!prune_unsupported(node, ls, puzzle->tables.line_cells[line])
		|| is_line_exact(node, line, ls))
		node->domain.exact_lines |= 1u << line;
}

/*
** Runs line support on a clued line with few permutations, where the table
** makes it as cheap as the clue-bound check. Returns whether it ran.
*/
int	solve_small_line(t_solver_state *puzzle, int line)
{
	const t_constraint_pair	*pair;
	int						words;

	if (puzzle->line_support.table.size != puzzle->run.size)
		return (0);
	pair = &puzzle->run.constraint_pairs[line];
	words = puzzle->line_support.table.classes[pair->fwd_val][
		pair->bwd_val].words;
	if (words == 0 || words > LINE_CLASS_SMALL)
		return (0);
	solve_line(puzzle, line);
	if (!puzzle->run.cur_node->domain.is_invalid)
		mark_line_run(puzzle->run.cur_node, line);
	return (1);
}

/*
** Line propagation on a line whose entropy passes the limits: every
** candidate that line support finds in no permutation of the line, under its
** position masks and both clues together, is removed; a line without any
** permutation invalidates the node. Support is exact, except on lines with
** many candidates (line_interval.h). The workspace is the solver's. A line
** without clues is skipped, as the singles propagation already enforces
** all-different, and so is one unchanged since its last fixpoint. Every run
** restarts the propagation method's clock on the line once its prunings,
** and the singles they force, are applied, whether it came from the method
** itself or from a validity check: none of those reductions makes the line
** due again. Returns whether the limits let the line through; its clues then
** hold as far as line support can tell.
*/
int	process_constraint(t_solver_state *puzzle, int idx,
		const t_constr_limits *limits)
{
	t_node_state	*node;

	if (!check_ratios(puzzle, idx, limits))
		return (0);
	node = puzzle->run.cur_node;
	if ((puzzle->run.clued_lines & ~node->domain.exact_lines) & (1u << idx))
		solve_line(puzzle, idx);
	if (!node->domain.is_invalid)
		mark_line_run(node, idx);
	return (1);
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
