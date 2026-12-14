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

/*
** Potential of a line with the given global and line entropy: the global
** entropy plus the line's own, weighted by SCHED_LOCAL_WEIGHT and the
** number of lines so that a line carrying its share of the reduction counts
** about as much as the global term. Negative weights act as 0.
*/
int	sched_potential(const t_node_state *node, int total, int entropy)
{
	double	weight;

	weight = solver_params(node->solver)->sched_local_weight;
	if (weight < 0)
		weight = 0;
	return (total + (int)(2.0 * node->size * weight * entropy));
}

int	entropy_potential(const t_node_state *node, int entropy)
{
	return (sched_potential(node, node->domain.remaining_entropy, entropy));
}

int	line_potential(const t_node_state *node, int line)
{
	return (entropy_potential(node, line_entropy(node, line)));
}

/*
** Records that visibility propagation just ran on a line: its clock there
** restarts at the current global and line entropy.
*/
void	mark_line_run(t_node_state *node, int line)
{
	node->sched_marks.dp_total[line] = node->domain.remaining_entropy;
	node->sched_marks.dp_line[line] = line_entropy(node, line);
}
