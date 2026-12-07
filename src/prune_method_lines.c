/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_method_lines.c                               :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/06 16:44:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/06 16:44:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "prune_method_lines.h"
#include "prune_check_constr.h"
#include "prune_lookahead.h"
#include "solution_storage.h"

/*
** Visibility propagation applies to open lines with a clue that pass the
** global and local entropy gates.
*/
static unsigned int	constr_lines(t_solver_state *puzzle,
						const t_prune_routine_cfg *cfg, unsigned int open)
{
	t_constr_limits		limits;
	t_constraint_pair	*pair;
	unsigned int		lines;
	int					line;

	if (puzzle->cur_node->domain.remaining_entropy
		< cfg->check_constr_global_min_entropy)
		return (0);
	limits.min_entropy = cfg->check_constr_min_entropy;
	limits.max_entropy = cfg->check_constr_max_entropy;
	limits.global_min_entropy = cfg->check_constr_global_min_entropy;
	lines = 0;
	line = -1;
	while (++line < 2 * puzzle->size)
	{
		pair = &puzzle->constraint_pairs[line];
		if ((open & (1u << line)) && (pair->fwd_val || pair->bwd_val)
			&& check_ratios(puzzle, line, puzzle->size, &limits))
			lines |= 1u << line;
	}
	return (lines);
}

static unsigned int	lookahead_lines(t_solver_state *puzzle,
						const t_prune_routine_cfg *cfg, unsigned int open)
{
	if (solution_limit_reached(puzzle)
		|| puzzle->cur_node->tree.lookahead_depth >= MAX_LOOKAHEAD_DEPTH
		|| get_enabled_passes(puzzle->cur_node, &cfg->lookahead)
		== LOOKAHEAD_NONE)
		return (0);
	return (open);
}

/*
** Lines a method can work on now. A gated-off line is never scheduled, so
** it neither consumes the method's checkpoint nor delays other methods.
*/
unsigned int	method_lines(t_solver_state *puzzle,
					const t_prune_routine_cfg *cfg, int method,
					unsigned int open)
{
	if (method == PRUNE_CONSTR)
		return (constr_lines(puzzle, cfg, open));
	return (lookahead_lines(puzzle, cfg, open));
}
