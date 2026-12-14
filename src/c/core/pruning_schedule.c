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
** Per level, the weights of the global and the line entropy drop. Level 0
** is the potential of line_potential, with the same rounding.
*/
static void	init_level_weights(const t_node_state *node, t_line_sched *sched)
{
	const t_solver_params	*p;
	int						level;

	p = solver_params(node->solver);
	level = -1;
	while (++level < PRIORITY_LEVELS)
	{
		sched->total_weight[level] = get_sched_level_weight(p, level, 0);
		sched->line_weight[level] = 2.0 * node->size
			* get_sched_level_weight(p, level, 1);
	}
}

/*
** Entropies and potentials of every line (see line_potential); lines with
** entropy left are open.
*/
void	compute_line_sched(const t_node_state *node, t_line_sched *sched)
{
	int	line;
	int	entropy;

	sched->open = 0;
	sched->total = node->domain.remaining_entropy;
	init_level_weights(node, sched);
	line = -1;
	while (++line < 2 * node->size)
	{
		entropy = line_entropy(node, line);
		if (entropy > 0)
			sched->open |= 1u << line;
		sched->entropy[line] = entropy;
		sched->potential[line] = entropy_potential(node, entropy);
	}
}

/*
** Checkpoints are taken before the method runs. The lookahead keeps them,
** so whatever it prunes counts towards its next run. Visibility propagation
** re-marks each line after its line support pruned it (process_constraint);
** a scheduled line whose line support does not run keeps this checkpoint.
*/
void	checkpoint_lines(t_node_state *node, const t_line_sched *sched,
			int method, unsigned int lines)
{
	int	line;

	line = -1;
	while (++line < 2 * node->size)
	{
		if (lines & (1u << line))
		{
			node->sched_marks.total[method][line] = sched->total;
			node->sched_marks.line[method][line] = sched->entropy[line];
		}
	}
	node->sched_marks.ran[method] |= lines & ((1u << (2 * node->size)) - 1);
}
