/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_priority.c                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/12 20:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/12 20:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "pruning_schedule.h"
#include "params_period_matrix.h"
#include "params_config.h"

/*
** Progress of q.line since method `since` last ran there, as priority
** q.level sees it. Level 0 is the drop of the line potential, rebuilt from
** the marks with the rounding of line_potential; levels 1 and 2 weigh the
** global and the line entropy drop with their own weights.
*/
static double	level_progress(const t_node_state *node,
					const t_line_sched *s, int since, t_level_query q)
{
	int	total;
	int	entropy;

	total = node->sched_marks.total[since][q.line];
	entropy = node->sched_marks.line[since][q.line];
	if (q.level == 0)
		return ((double)(total + (int)(s->line_weight[0] * entropy))
			- s->potential[q.line]);
	return (s->total_weight[q.level] * (total - s->total)
		+ s->line_weight[q.level] * (entropy - s->entropy[q.line]));
}

/*
** The due test of q.level: the progress clears its wait, period times the
** matrix entry times the level factor, strictly since q.method's own clock
** started and at least since every other method ran on the line; a method
** that never ran there imposes no wait. A line where q.method never ran is
** at level 0 at most.
*/
static int	clears_level(const t_node_state *node, const t_line_sched *s,
				t_level_query q)
{
	const t_solver_params	*p;
	double					factor;
	double					progress;
	double					wait;
	int						since;

	if (q.level > 0 && !(node->sched_marks.ran[q.method] & (1u << q.line)))
		return (0);
	p = solver_params(node->solver);
	factor = get_priority_factor(p, q.method, q.level);
	since = -1;
	while (++since < PRUNE_METHOD_COUNT)
	{
		if (since != q.method
			&& !(node->sched_marks.ran[since] & (1u << q.line)))
			continue ;
		progress = level_progress(node, s, since, q);
		wait = s->period * get_period_multiplier(p, q.method, since) * factor;
		if (since == q.method && progress <= wait)
			return (0);
		if (since != q.method && progress < wait)
			return (0);
	}
	return (1);
}

/* The candidate lines on which q.method clears priority level q.level. */
unsigned int	level_lines(const t_node_state *node, const t_line_sched *sched,
					unsigned int candidates, t_level_query q)
{
	unsigned int	lines;

	lines = 0;
	q.line = -1;
	while (++q.line < 2 * node->size)
	{
		if ((candidates & (1u << q.line)) && clears_level(node, sched, q))
			lines |= 1u << q.line;
	}
	return (lines);
}

/* Lines where the method is due at all: priority level 0. */
unsigned int	due_lines(const t_node_state *node, const t_line_sched *sched,
					int method, unsigned int candidates)
{
	t_level_query	q;

	q.method = method;
	q.line = 0;
	q.level = 0;
	return (level_lines(node, sched, candidates, q));
}
