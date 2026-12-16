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

/*
** The global entropy and the open lines: those with entropy left.
*/
void	compute_line_sched(const t_node_state *node, t_line_sched *sched)
{
	int	line;

	sched->open = 0;
	sched->total = node->domain.remaining_entropy;
	line = -1;
	while (++line < 2 * node->size)
	{
		if (line_entropy(node, line) > 0)
			sched->open |= 1u << line;
	}
}

/*
** Visibility propagation is due on a line once the global entropy fell by
** more than the period since it last ran there.
*/
static int	is_line_due(const t_node_state *node, const t_line_sched *s,
				int line)
{
	return ((double)(node->sched_marks.dp_total[line] - s->total)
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
** does not run keeps this checkpoint.
*/
void	checkpoint_lines(t_node_state *node, const t_line_sched *sched,
			unsigned int lines)
{
	int	line;

	line = -1;
	while (++line < 2 * node->size)
	{
		if (lines & (1u << line))
			node->sched_marks.dp_total[line] = sched->total;
	}
}
