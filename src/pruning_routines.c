/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   pruning_routines.c                                 :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/20 23:59:00 by towang            #+#    #+#             */
/*   Updated: 2026/06/26 13:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "pruning_routines.h"
#include "prune_lookahead.h"
#include "prune_check_constr.h"

static void	run_check_constr_routine(t_solver_state *puzzle,
				const t_prune_routine_cfg *cfg, unsigned int lines)
{
	t_constr_limits	limits;

	limits.min_entropy = cfg->check_constr_min_entropy;
	limits.max_entropy = cfg->check_constr_max_entropy;
	limits.global_min_entropy = cfg->check_constr_global_min_entropy;
	prune_check_constr(puzzle, lines, &limits);
}

/*
** Runs one method on the frozen set of scheduled lines. Only D1 records
** lookahead branching scores.
*/
void	run_pruning_routine(t_solver_state *puzzle,
			const t_prune_routine_cfg *cfg, int method, unsigned int lines)
{
	puzzle->prune_runs_count++;
	if (method == PRUNE_CONSTR)
		run_check_constr_routine(puzzle, cfg, lines);
	else
		run_lookahead(puzzle, &cfg->lookahead, lines, method == PRUNE_D1);
}
