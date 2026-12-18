/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   pruning_schedule.c                                 :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/06 16:44:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/06 16:44:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "pruning_schedule.h"
#include "params_config.h"

/*
** The global entropy, every line's entropy and the open lines: those with
** entropy left. The line term is scaled by max / line_max so that both terms
** move alike when every cell loses the same share of its entropy; the share
** CP_CLOCK_LINE_SHARE (clamped to [0, 1]) splits the weight between them.
** CP_PERIOD_MAX_SHARE is clamped to [0, 1] too.
*/
static double	clamp_share(double share)
{
	if (share < 0)
		return (0);
	if (share > 1)
		return (1);
	return (share);
}

void	compute_line_sched(const t_node_state *node, t_line_sched *sched)
{
	int		line;
	double	share;

	share = clamp_share(solver_params(node->solver)->cp_clock_line_share);
	sched->max_share = clamp_share(
			solver_params(node->solver)->cp_period_max_share);
	sched->open = 0;
	sched->total = node->domain.remaining_entropy;
	sched->total_weight = 1.0 - share;
	sched->line_weight = share * node->solver->run.max_entropy
		/ line_max_entropy(node);
	line = -1;
	while (++line < 2 * node->size)
	{
		sched->entropy[line] = line_entropy(node, line);
		if (sched->entropy[line] > 0)
			sched->open |= 1u << line;
	}
}

/*
** Visibility propagation is due on a line once the weighted drop of the
** global and the line entropy since it last ran there exceeds the period.
** Line support depends only on the line's position masks, so a line where
** it last pruned nothing (idle) and whose entropy has not changed since is
** never due: it would prune nothing again. After a run that pruned, the
** singles it forced may shrink the line beyond what line support saw, so
** such a line is not skipped.
**
** The drop can never exceed the weighted entropy the line had at its last
** run, while the period grows without bound as the entropy shrinks. A period
** above that ceiling would close the line for good, like a hard gate, so the
** period is capped at CP_PERIOD_MAX_SHARE of it: the line is due again at
** the latest once that share is gone. A share of 1 leaves the period as is.
*/
static int	is_line_due(const t_node_state *node, const t_line_sched *s,
				int line)
{
	const t_sched_marks	*m;
	double				period;
	double				ceiling;

	m = &node->sched_marks;
	if (((m->dp_idle >> line) & 1u) && m->dp_line[line] == s->entropy[line])
		return (0);
	period = s->period;
	ceiling = s->max_share * (s->total_weight * m->dp_total[line]
			+ s->line_weight * m->dp_line[line]);
	if (period > ceiling)
		period = ceiling;
	return (s->total_weight * (m->dp_total[line] - s->total)
		+ s->line_weight * (m->dp_line[line] - s->entropy[line])
		> period);
}

unsigned int	due_lines(const t_node_state *node, const t_line_sched *sched,
					unsigned int candidates)
{
	unsigned int	lines;
	int				line;

	lines = 0;
	line = -1;
	while (++line < 2 * node->size)
	{
		if ((candidates & (1u << line)) && is_line_due(node, sched, line))
			lines |= 1u << line;
	}
	return (lines);
}

/*
** Checkpoints are taken before visibility propagation runs. It re-marks
** each line after its line support pruned it (process_constraint), so its
** own prunings never make it due again; a scheduled line whose line support
** does not run keeps this checkpoint and is not idle.
*/
void	checkpoint_lines(t_node_state *node, const t_line_sched *sched,
			unsigned int lines)
{
	int	line;

	line = -1;
	while (++line < 2 * node->size)
	{
		if (lines & (1u << line))
		{
			node->sched_marks.dp_total[line] = sched->total;
			node->sched_marks.dp_line[line] = sched->entropy[line];
			node->sched_marks.dp_idle &= ~(1u << line);
		}
	}
}
