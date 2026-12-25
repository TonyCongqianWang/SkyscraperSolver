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
#include "kept_path.h"
#include "layer_rows.h"
#include "search_steps.h"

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

/* A lookahead at the root: probes the digits of a cell unless it has many. */
static int	probe_cell(t_solver_state *puzzle, int column, int row)
{
	t_candidate	choice;
	int			digits;
	int			digit;

	choice.at[COLUMN] = column;
	choice.at[ROW] = row;
	digits = get_column(get_candidates(puzzle->run.cur_node, COLUMN, column),
			row);
	if (bit_count(digits) > puzzle->run.restarts + 1)
		return (1);
	digit = puzzle->run.size;
	while (--digit >= 0)
	{
		digits = get_column(get_candidates(puzzle->run.cur_node, COLUMN,
					column), row);
		if (!(digits >> digit & 1) || search_timeout_check(&puzzle->timeout,
				puzzle->run.nodes_visited, &puzzle->stop))
			continue ;
		choice.at[DIGIT] = digit;
		if (enter_child(puzzle, choice))
			puzzle->run.cur_node--;
		else if (!leave_child(puzzle))
			return (0);
	}
	return (1);
}

int	restart(t_solver_state *puzzle)
{
	int	cell;
	int	size;

	keep_path(puzzle);
	puzzle->run.cur_node = puzzle->run.nodes;
	puzzle->run.restarts++;
	puzzle->run.attempt_nodes *= 2;
	size = puzzle->run.size;
	cell = -1;
	while (++cell < size * size)
	{
		if (!probe_cell(puzzle, cell % size, cell / size))
			return (0);
	}
	start_attempt(puzzle);
	return (1);
}
