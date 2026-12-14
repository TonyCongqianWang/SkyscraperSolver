/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   value_lookahead.c                                  :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/14 18:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/14 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "value_lookahead.h"
#include "params_config.h"
#include "bit_ops.h"

/* Cells where value v (0-based) is still a candidate. */
int	value_entropy(const t_node_state *node, int v)
{
	int	count;
	int	line;

	count = 0;
	line = -1;
	while (++line < node->size)
		count += bit_count(node->domain.constrs.positions[line][v]);
	return (count);
}

/* Restarts the clocks of the given values at the node's entropies. */
void	mark_values(t_node_state *node, unsigned int values)
{
	int	v;

	v = -1;
	while (++v < node->size)
	{
		if (values & (1u << v))
		{
			node->sched_marks.val_total[v] = node->domain.remaining_entropy;
			node->sched_marks.val_entropy[v] = value_entropy(node, v);
		}
	}
}

/*
** Values whose lookahead is due: the drop of the global entropy and of the
** value's own entropy since it was last probed, weighted by
** LA_VALUE_TOTAL_WEIGHT and LA_VALUE_LOCAL_WEIGHT, exceeds the lookahead's
** period. A value's entropy is its candidate count times the empty grid's
** mean entropy per candidate (max / size^3): when every value loses
** candidates alike, the global term moves size times faster.
*/
unsigned int	due_values(const t_node_state *node, double period)
{
	const t_solver_params	*p;
	unsigned int			values;
	double					progress;
	double					per_candidate;
	int						v;

	p = solver_params(node->solver);
	per_candidate = (double)node->solver->run.max_entropy
		/ (node->size * node->size * node->size);
	values = 0;
	v = -1;
	while (++v < node->size)
	{
		progress = p->la_value_total_weight
			* (node->sched_marks.val_total[v] - node->domain.remaining_entropy)
			+ p->la_value_local_weight * per_candidate
			* (node->sched_marks.val_entropy[v] - value_entropy(node, v));
		if (progress > period)
			values |= 1u << v;
	}
	return (values);
}
