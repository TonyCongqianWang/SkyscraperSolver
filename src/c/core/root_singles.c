/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   root_singles.c                                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/14 18:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/14 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "root_domain.h"
#include "singles_queue.h"
#include "bit_ops.h"

/* A line digit's entropy; one without a place invalidates the node. */
static void	queue_line_digit(t_node_state *node, int line, int digit)
{
	int	count;
	int	entropy;

	count = bit_count(node->domain.constrs.positions[line][digit]);
	entropy = node->solver->tables.constr_entropy_cum[count];
	node->domain.remaining_entropy += entropy;
	node->domain.digit_entropy[line] += entropy;
	if (count == 0)
		node->domain.is_invalid = 1;
	else if (count == 1)
		push_single(node->solver, MAX_CELL_COUNT + line * MAX_SIZE + digit);
}

/*
** Completes a domain written at once: adds the entropy of its lines and
** queues its singles, cells last so that they are placed first.
*/
void	queue_root_singles(t_node_state *node)
{
	int	line;
	int	digit;
	int	cell;

	line = -1;
	while (++line < 2 * node->size)
	{
		digit = -1;
		while (++digit < node->size)
			queue_line_digit(node, line, digit);
	}
	cell = -1;
	while (++cell < node->size * node->size)
	{
		if (node->domain.valid_val_bmps[cell] == 0)
			node->domain.is_invalid = 1;
		else if (bit_count(node->domain.valid_val_bmps[cell]) == 1)
			push_single(node->solver, cell);
	}
}
