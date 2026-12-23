/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   value_probe.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/05 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/11/05 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "value_probe.h"
#include "constraint_checking.h"
#include "fixed_cells.h"
#include "grid_interface.h"
#include "bit_ops.h"
#include "work_instrumentation.h"

/*
** Whether the clues of the cell's column and row can still be met with the
** cell holding only the candidate bit and its peers without it, read in
** place on the node's domains.
*/
static int	candidate_holds(t_solver_state *puzzle, int cell, int bit)
{
	int	size;

	size = puzzle->run.size;
	return (check_line_clues_with(puzzle, cell % size, cell, bit)
		&& check_line_clues_with(puzzle, size + cell / size, cell, bit));
}

/*
** Probes the cell's candidates among values and removes those that fail.
** A removal may take further candidates of the cell, or fix it.
*/
static void	probe_cell(t_solver_state *puzzle, int cell, unsigned int values)
{
	t_node_state	*node;
	int				bits;
	int				bit;

	node = puzzle->run.cur_node;
	bits = node->domain.valid_val_bmps[cell] & (int)values;
	while (bits && !is_cell_fixed(node, cell) && !node->domain.is_invalid)
	{
		bit = bits & -bits;
		bits ^= bit;
		puzzle->run.probe_count++;
		if (candidate_holds(puzzle, cell, bit))
			continue ;
		puzzle->run.failed_probe_count++;
		set_cell_invalid(puzzle, cell, lowest_bit_idx(bit) + 1);
		bits &= node->domain.valid_val_bmps[cell];
	}
}

/*
** Probes, cell by cell, every candidate of the values in the set. A probe
** makes no assignment and copies no node: it only tests the clues of the
** candidate's two lines.
*/
void	run_value_probes(t_solver_state *puzzle, unsigned int values)
{
	t_node_state	*node;
	int				cell;

	node = puzzle->run.cur_node;
	puzzle->run.probe_runs_count++;
	cell = -1;
	while (++cell < puzzle->run.squared_size && !node->domain.is_invalid
		&& !node->domain.is_complete)
	{
		work_add(&puzzle->work, WORK_PROBE_SCAN, 1);
		probe_cell(puzzle, cell, values);
	}
}
