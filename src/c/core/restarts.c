/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   restarts.c                                         :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "restarts.h"
#include "bit_ops.h"
#include "candidate_rows.h"
#include "kept_path.h"
#include "layer_rows.h"
#include "search_steps.h"
#include <string.h>

static void	start_attempt(t_solver_state *puzzle)
{
	puzzle->run.attempt_start = puzzle->run.nodes_visited;
	puzzle->run.returned_to = puzzle->tables.restart_levels;
}

void	init_restarts(t_solver_state *puzzle)
{
	puzzle->run.restarts = 0;
	puzzle->run.kept_length = 0;
	puzzle->run.attempt_nodes = puzzle->tables.restart_nodes;
	start_attempt(puzzle);
}

static int	get_digits(const t_solver_state *puzzle, t_candidate cell)
{
	return (get_column(get_candidates(puzzle->run.cur_node, COLUMN,
				cell.at[COLUMN]), cell.at[ROW]));
}

/*
** A lookahead at the root: probes the digits of a cell unless it has too many.
** Keeps what some digit leaves, unless the digits that failed settled the cell.
*/
static int	probe_cell(t_solver_state *puzzle, t_candidate cell)
{
	t_candidate_rows	rows;
	int					digits;

	digits = get_digits(puzzle, cell);
	if (!digits || bit_count(digits) > 2 * puzzle->run.restarts)
		return (1);
	memset(&rows, 0, sizeof(rows));
	while (digits)
	{
		if (search_timeout_check(&puzzle->timeout, puzzle->run.nodes_visited,
				&puzzle->stop))
			return (1);
		cell.at[DIGIT] = highest_bit(digits);
		if (enter_child(puzzle, cell))
			add_candidates(puzzle->run.cur_node--, puzzle->run.size, &rows);
		else if (!leave_child(puzzle))
			return (0);
		digits &= get_digits(puzzle, cell) & ((1 << cell.at[DIGIT]) - 1);
	}
	return (!get_digits(puzzle, cell) || keep_only(puzzle, &rows));
}

int	restart(t_solver_state *puzzle)
{
	t_candidate	cell;
	int			i;

	keep_path(puzzle);
	puzzle->run.cur_node = puzzle->run.nodes;
	puzzle->run.restarts++;
	puzzle->run.attempt_nodes *= 2;
	i = -1;
	while (++i < puzzle->run.squared_size)
	{
		cell.at[COLUMN] = i % puzzle->run.size;
		cell.at[ROW] = i / puzzle->run.size;
		if (!probe_cell(puzzle, cell))
			return (0);
	}
	start_attempt(puzzle);
	return (1);
}
