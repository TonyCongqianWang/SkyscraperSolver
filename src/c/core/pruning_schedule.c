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
#include "params_period_matrix.h"
#include "params_config.h"

/*
** Potentials of every line (see line_potential); lines with entropy left
** are open.
*/
void	compute_line_sched(const t_node_state *node, t_line_sched *sched)
{
	int	line;
	int	entropy;

	sched->open = 0;
	line = -1;
	while (++line < 2 * node->size)
	{
		entropy = line_entropy(node, line);
		if (entropy > 0)
			sched->open |= 1u << line;
		sched->potential[line] = entropy_potential(node, entropy);
	}
}

/*
** A method is due on a line when the potential fell by more than its own
** period since it last ran there, and by at least the matrix multiple of
** the period since every other method last ran there.
*/
static int	is_line_due(const t_node_state *node, const t_line_sched *sched,
				int method, int line)
{
	const t_solver_params	*p;
	int						since;
	double					progress;
	double					wait;

	p = solver_params(node->solver);
	since = -1;
	while (++since < PRUNE_METHOD_COUNT)
	{
		progress = (double)node->sched_marks[since][line]
			- sched->potential[line];
		wait = sched->period * get_period_multiplier(p, method, since);
		if (since == method && progress <= wait)
			return (0);
		if (since != method && progress < wait)
			return (0);
	}
	return (1);
}

unsigned int	due_lines(const t_node_state *node, const t_line_sched *sched,
					int method, unsigned int candidates)
{
	unsigned int	lines;
	int				line;

	lines = 0;
	line = -1;
	while (++line < 2 * node->size)
	{
		if ((candidates & (1u << line))
			&& is_line_due(node, sched, method, line))
			lines |= 1u << line;
	}
	return (lines);
}

/*
** Checkpoints are taken before the method runs. A lookahead method keeps
** them, so whatever it prunes counts towards its next run. Visibility
** propagation re-marks each line when its line support starts
** (process_constraint), after earlier lines of the same run may have
** pruned; a scheduled line whose line support does not run keeps this
** checkpoint.
*/
void	checkpoint_lines(t_node_state *node, const t_line_sched *sched,
			int method, unsigned int lines)
{
	int	line;

	line = -1;
	while (++line < 2 * node->size)
	{
		if (lines & (1u << line))
			node->sched_marks[method][line] = sched->potential[line];
	}
}
