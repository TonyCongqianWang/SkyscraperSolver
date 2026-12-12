/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_strat_select.c                               :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/12 20:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/12 20:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "prune_strat_select.h"
#include "prune_method_lines.h"
#include "pruning_configs.h"

/*
** Configures q->method and returns its lines at its highest priority level
** above q->level, the level that must be beaten; q->level becomes that
** level. No lines when no level above it has any.
*/
static unsigned int	top_lines(t_solver_state *puzzle, const t_line_sched *s,
						t_prune_routine_cfg *cfg, t_level_query *q)
{
	unsigned int	candidates;
	unsigned int	lines;
	int				floor;

	init_prune_cfg(cfg, puzzle->run.cur_node, q->method, s->bucket);
	candidates = method_lines(puzzle, cfg, q->method, s->open);
	floor = q->level;
	q->level = PRIORITY_LEVELS;
	while (candidates && --q->level > floor)
	{
		lines = level_lines(puzzle->run.cur_node, s, candidates, *q);
		if (lines)
			return (lines);
	}
	return (0);
}

/*
** The method with the highest priority level on any line it can work on,
** ties going to the precedence order (only a higher level replaces the
** best so far), and its lines at that level in lines[method]. Level -1:
** no method is due anywhere. Configures every method it looks at in cfg.
*/
t_level_query	select_pruning_method(t_solver_state *puzzle,
					const t_line_sched *s, t_prune_routine_cfg *cfg,
					unsigned int *lines)
{
	t_level_query	q;
	t_level_query	best;

	best.method = -1;
	best.level = -1;
	best.line = 0;
	q.line = 0;
	q.method = -1;
	while (++q.method < PRUNE_METHOD_COUNT && best.level < PRIORITY_LEVELS - 1)
	{
		q.level = best.level;
		lines[q.method] = top_lines(puzzle, s, &cfg[q.method], &q);
		if (lines[q.method])
			best = q;
	}
	return (best);
}
