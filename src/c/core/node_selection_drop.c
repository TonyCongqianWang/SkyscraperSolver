/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection_drop.c                              :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/16 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/16 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "node_selection_drop.h"
#include "bit_ops.h"
#include "work_instrumentation.h"

/*
** Assigning value: the cell keeps one candidate, its other candidates leave
** their places, the value collapses in both lines and leaves every peer.
** The cell itself is in both peer sums and is taken out again.
*/
static int	pos_drop(t_node_state *node, const t_drop_terms *dt,
				int cell, int v)
{
	const int	*cc;
	int			n;
	int			col;
	int			row;

	cc = node->solver->run.cell_entropy_cum;
	n = bit_count(node->domain.valid_val_bmps[cell]);
	col = cell % node->size;
	row = node->size + cell / node->size;
	return (cc[n] - cc[1]
		+ dt->others[cell] - dt->dl[col][v] - dt->dl[row][v]
		+ dt->coll[col][v] + dt->coll[row][v]
		+ dt->peers[col][v] + dt->peers[row][v]
		- 2 * (cc[n] - cc[n - 1]) - dt->dl[row][v] - dt->dl[col][v]);
}

/* Removing value: one candidate of the cell and one place per line. */
static int	neg_drop(t_node_state *node, const t_drop_terms *dt,
				int cell, int v)
{
	const int	*cc;
	int			n;

	cc = node->solver->run.cell_entropy_cum;
	n = bit_count(node->domain.valid_val_bmps[cell]);
	return (cc[n] - cc[n - 1] + dt->dl[cell % node->size][v]
		+ dt->dl[node->size + cell / node->size][v]);
}

double	drop_term(t_node_state *node, const t_drop_terms *dt,
			int cell, int value)
{
	double	term;

	work_add(&node->solver->work, WORK_DOMAIN_SCAN, 1);
	term = 0.0;
	if (dt->w_pos != 0.0)
		term += dt->w_pos * pos_drop(node, dt, cell, value) / dt->norm;
	if (dt->w_neg != 0.0)
		term += dt->w_neg * neg_drop(node, dt, cell, value) / dt->norm;
	return (term);
}
