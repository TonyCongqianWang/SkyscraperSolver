/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_potential.c                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/06 16:44:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/06 16:44:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "pruning_schedule.h"
#include "params_config.h"
#include "bit_ops.h"

int	line_entropy(const t_node_state *node, int line)
{
	int	entropy;
	int	digit;

	entropy = 0;
	digit = -1;
	while (++digit < node->size)
		entropy += node->solver->run.constr_entropy_cum[
			bit_count(node->domain.constrs.positions[line][digit])];
	return (entropy);
}

/* Entropy of a line with every digit possible in every cell. */
int	line_max_entropy(const t_node_state *node)
{
	return (node->size * node->solver->run.constr_entropy_cum[node->size]);
}

/*
** Records that visibility propagation just ran on a line: its clock there
** restarts at the current global and line entropy, and the line is idle when
** the run pruned nothing (see is_line_due).
*/
void	mark_line_run(t_node_state *node, int line, int changed)
{
	node->sched_marks.dp_total[line] = node->domain.remaining_entropy;
	node->sched_marks.dp_line[line] = line_entropy(node, line);
	if (changed)
		node->sched_marks.dp_idle &= ~(1u << line);
	else
		node->sched_marks.dp_idle |= 1u << line;
}
