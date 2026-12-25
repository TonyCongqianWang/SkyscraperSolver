/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   kept_path.c                                        :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "kept_path.h"
#include "bit_ops.h"
#include "candidates.h"
#include "layer_rows.h"
#include "propagation.h"
#include "search_steps.h"
#include <string.h>

void	keep_path(t_solver_state *puzzle)
{
	int	length;

	length = get_depth(puzzle);
	puzzle->run.kept_length = length;
	memcpy(puzzle->run.kept_choices, puzzle->run.choices,
		length * sizeof(*puzzle->run.choices));
	memcpy(puzzle->run.kept_nodes, puzzle->run.nodes + 1,
		length * sizeof(*puzzle->run.nodes));
}

static int	is_placed(const t_node_state *node, t_candidate candidate)
{
	int	column;
	int	row;

	column = candidate.at[COLUMN];
	row = candidate.at[ROW];
	return (!(get_row(get_unplaced(node, DIGIT), row) >> column & 1)
		&& get_row(get_line(node, ROW, row, 1), candidate.at[DIGIT])
		>> column & 1);
}

/* Removes the candidates of a row that the other node does not have. */
static void	remove_missing(t_solver_state *puzzle,
						const t_node_state *other, int row)
{
	t_spots	line;
	t_spots	missing;

	line = get_line(other, ROW, row, 1);
	missing = get_candidates(puzzle->run.cur_node, ROW, row);
	missing.square &= ~line.square;
	missing.border &= ~line.border & ((1 << BORDER_BITS) - 1);
	while (missing.square)
	{
		remove_candidate(puzzle, get_candidate(ROW, row, 0,
				lowest_long_bit(missing.square)), VIEW_COUNT);
		missing.square &= missing.square - 1;
	}
	while (missing.border)
	{
		remove_candidate(puzzle, get_candidate(ROW, row, 1,
				lowest_long_bit(missing.border)), VIEW_COUNT);
		missing.border &= missing.border - 1;
	}
}

int	apply_kept_path(t_solver_state *puzzle)
{
	int	i;
	int	row;

	i = -1;
	while (++i < puzzle->run.kept_length
		&& is_placed(puzzle->run.cur_node, puzzle->run.kept_choices[i]))
	{
		row = -1;
		while (++row < puzzle->run.size)
			remove_missing(puzzle, &puzzle->run.kept_nodes[i], row);
		if (!propagate(puzzle))
			return (0);
	}
	return (1);
}
