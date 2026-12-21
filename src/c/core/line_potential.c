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
#include "line_masks.h"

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
** The line's share of the global entropy, as the pruning schedule sees it:
** the entropy of its cells plus that of its digits' positions. Every
** candidate the line loses lowers it, so an unchanged value means an
** unchanged line.
*/
int	sched_line_entropy(const t_node_state *node, int line)
{
	int	entropy;
	int	pos;

	entropy = line_entropy(node, line);
	pos = -1;
	while (++pos < node->size)
		entropy += node->solver->run.cell_entropy_cum[bit_count(
				node->domain.valid_val_bmps[
				line_cell_idx(line, pos, node->size)])];
	return (entropy);
}

/* Schedule entropy of a line with every digit possible in every cell. */
int	sched_line_max_entropy(const t_node_state *node)
{
	return (line_max_entropy(node)
		+ node->size * node->solver->run.cell_entropy_cum[node->size]);
}

/*
** Records that visibility propagation just ran on a line: its clock there
** restarts at the current global and line entropy, and the line is idle when
** the run pruned nothing (see is_line_due).
*/
void	mark_line_run(t_node_state *node, int line, int changed)
{
	node->sched_marks.dp_total[line] = node->domain.remaining_entropy;
	node->sched_marks.dp_line[line] = sched_line_entropy(node, line);
	if (changed)
		node->sched_marks.dp_idle &= ~(1u << line);
	else
		node->sched_marks.dp_idle |= 1u << line;
}
