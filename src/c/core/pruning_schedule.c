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
** The global entropy, every line's schedule entropy (its cells and its
** digits' positions, see sched_line_entropy) and the open lines: those with
** entropy left. The line term is scaled by max / line_max so that both terms
** move alike when every cell loses the same share of its entropy; the share
** CP_CLOCK_LINE_SHARE (clamped to [0, 1]) splits the weight between them.
*/
void	compute_line_sched(const t_node_state *node, t_line_sched *sched)
{
	int		line;
	double	share;

	share = solver_params(node->solver)->cp_clock_line_share;
	if (share < 0)
		share = 0;
	if (share > 1)
		share = 1;
	sched->open = 0;
	sched->total = node->domain.remaining_entropy;
	sched->total_weight = 1.0 - share;
	sched->line_weight = share * node->solver->run.max_entropy
		/ sched_line_max_entropy(node);
	line = -1;
	while (++line < 2 * node->size)
	{
		sched->entropy[line] = sched_line_entropy(node, line);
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
*/
static int	is_line_due(const t_node_state *node, const t_line_sched *s,
				int line)
{
	const t_sched_marks	*m;

	m = &node->sched_marks;
	if (((m->dp_idle >> line) & 1u) && m->dp_line[line] == s->entropy[line])
		return (0);
	return (s->total_weight * (m->dp_total[line] - s->total)
		+ s->line_weight * (m->dp_line[line] - s->entropy[line])
		> s->period);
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
