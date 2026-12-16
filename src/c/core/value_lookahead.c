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

/* LA_CLOCK_VALUE_SHARE, clamped to [0, 1]. */
static double	value_share(const t_node_state *node)
{
	double	share;

	share = solver_params(node->solver)->la_clock_value_share;
	if (share < 0)
		return (0);
	if (share > 1)
		return (1);
	return (share);
}

/*
** Values whose lookahead is due: the drop of the value's own entropy and of
** the global entropy since it was last probed, split by LA_CLOCK_VALUE_SHARE,
** exceeds the lookahead's period. A value's entropy is its candidate count
** times the empty grid's mean entropy per candidate (max / size^3); the
** global term is divided by size, so both terms move alike when every value
** loses candidates alike.
*/
unsigned int	due_values(const t_node_state *node, double period)
{
	unsigned int	values;
	double			progress;
	double			per_candidate;
	double			share;
	int				v;

	share = value_share(node);
	per_candidate = (double)node->solver->run.max_entropy
		/ (node->size * node->size * node->size);
	values = 0;
	v = -1;
	while (++v < node->size)
	{
		progress = share * per_candidate
			* (node->sched_marks.val_entropy[v] - value_entropy(node, v))
			+ (1.0 - share) / node->size
			* (node->sched_marks.val_total[v] - node->domain.remaining_entropy);
		if (progress > period)
			values |= 1u << v;
	}
	return (values);
}
