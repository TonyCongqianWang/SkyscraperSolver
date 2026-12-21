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
** Visibility propagation runs in two tiers. It runs at all only once the
** global entropy has dropped by more than the global period
** (CP_PERIOD_COEF_SCALE) since its last scheduled run; that mark moves to
** the entropy right after a run that executed at least one line. Then it
** runs only on the lines whose own entropy dropped by more than the line
** period (CP_LINE_PERIOD_COEF_SCALE) since their last run (due_lines).
*/
int	cp_globally_due(const t_node_state *node, double period)
{
	return (node->sched_marks.dp_global - node->domain.remaining_entropy
		> period);
}

/*
** Every line's schedule entropy (its cells and its digits' positions, see
** sched_line_entropy) and the open lines: those with entropy left. One unit
** of line entropy counts max / line_max in global entropy, so both periods
** are in the same units: a line that loses the same share of its entropy as
** the grid moves its clock as far as the global clock.
*/
void	compute_line_sched(const t_node_state *node, t_line_sched *sched)
{
	int		line;

	sched->open = 0;
	sched->line_unit = (double)node->solver->run.max_entropy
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
** A line is due once its entropy dropped by more than the line period since
** propagation last ran there. Line support depends only on the line's
** position masks, so a line where it last pruned nothing (idle) and whose
** entropy has not changed since is never due: it would prune nothing again.
** After a run that pruned, the singles it forced may shrink the line beyond
** what line support saw, so such a line is not skipped.
*/
static int	is_line_due(const t_node_state *node, const t_line_sched *s,
				int line)
{
	const t_sched_marks	*m;

	m = &node->sched_marks;
	if (((m->dp_idle >> line) & 1u) && m->dp_line[line] == s->entropy[line])
		return (0);
	return (s->line_unit * (m->dp_line[line] - s->entropy[line])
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
			node->sched_marks.dp_line[line] = sched->entropy[line];
			node->sched_marks.dp_idle &= ~(1u << line);
		}
	}
}
