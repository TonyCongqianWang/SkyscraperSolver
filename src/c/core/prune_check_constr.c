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
** Runs line support (line_support.h) on a clued line and removes the
** unsupported candidates: those in no permutation of the line under its
** position masks and both clues together. Support is exact, except on lines
** with many candidates (line_interval.h). A line without any valid
** permutation invalidates the node. Removals can force singles that reach
** back into the line, so it is at its fixpoint only if just the supported
** positions are left.
*/
void	solve_line(t_solver_state *puzzle, int line)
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

/* Whether the line has so few permutations that line support is cheap. */
int	is_line_small(const t_solver_state *puzzle, int line)
{
	const t_constraint_pair	*pair;
	const t_line_table		*table;
	int						words;

	table = &puzzle->line_support.table;
	if (table->size != puzzle->run.size)
		return (0);
	pair = &puzzle->run.constraint_pairs[line];
	words = table->classes[pair->fwd_val][pair->bwd_val].words;
	return (words > 0 && words <= LINE_CLASS_SMALL);
}
