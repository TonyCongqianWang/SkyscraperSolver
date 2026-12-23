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

/*
** The line's share of the global entropy, as the pruning schedule sees it:
** the entropy of its cells plus that of its digits' positions. Every
** candidate the line loses lowers it, so an unchanged value means an
** unchanged line.
*/
int	sched_line_entropy(const t_node_state *node, int line)
{
	return (node->domain.digit_entropy[line] + node->domain.cell_entropy[line]);
}

/* Schedule entropy of a line with every digit possible in every cell. */
int	sched_line_max_entropy(const t_node_state *node)
{
	return (node->size * (node->solver->tables.constr_entropy_cum[node->size]
			+ node->solver->tables.cell_entropy_cum[node->size]));
}

/* Entropy of the line's digits, as a share of an empty line's. */
double	relative_line_entropy(const t_node_state *node, int line)
{
	int	max_entropy;

	max_entropy = node->size
		* node->solver->tables.constr_entropy_cum[node->size];
	if (max_entropy <= 0)
		return (0.0);
	return ((double)node->domain.digit_entropy[line] / max_entropy);
}

/*
** Records that visibility propagation just ran on a line: its clock there
** restarts at the current line entropy.
*/
void	mark_line_run(t_node_state *node, int line)
{
	node->sched_marks.dp_line[line] = sched_line_entropy(node, line);
}
