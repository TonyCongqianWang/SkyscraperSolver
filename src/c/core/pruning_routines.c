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

/*
** Runs one method on the frozen set of scheduled lines. Only D1 records
** lookahead branching scores.
*/
void	run_pruning_routine(t_solver_state *puzzle,
			const t_prune_routine_cfg *cfg, int method, unsigned int lines)
{
	puzzle->run.prune_runs_count++;
	if (method == PRUNE_CONSTR)
		prune_check_constr(puzzle, lines, &cfg->constr);
	else
		run_lookahead(puzzle, &cfg->lookahead, lines, method == PRUNE_D1);
}
