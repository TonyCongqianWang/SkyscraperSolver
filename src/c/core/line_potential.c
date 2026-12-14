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
#include "params_period_matrix.h"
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

/*
** Line potential: global entropy plus the line's own entropy, weighted by
** the number of lines so that a line carrying its share of the reduction
** counts about as much as the global term. The level-0 progress of the
** scheduler compares potentials built this way (prune_priority.c).
*/
int	entropy_potential(const t_node_state *node, int entropy)
{
	double	weight;

	weight = get_sched_local_weight(solver_params(node->solver));
	return (node->domain.remaining_entropy
		+ (int)(2.0 * node->size * weight * entropy));
}

int	line_potential(const t_node_state *node, int line)
{
	return (entropy_potential(node, line_entropy(node, line)));
}

/*
** Records that a method just ran on a line, wherever it was called from:
** its clock on the line restarts at the current global and line entropy.
*/
void	mark_line_run(t_node_state *node, int method, int line)
{
	node->sched_marks.total[method][line] = node->domain.remaining_entropy;
	node->sched_marks.line[method][line] = line_entropy(node, line);
	node->sched_marks.ran[method] |= 1u << line;
}
