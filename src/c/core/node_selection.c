/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection.c                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "node_selection.h"
#include <limits.h>

/* The best digit of the row's best cell. */
static inline t_choice	choose_in_row(const t_solver_state *puzzle,
							const t_column_scores *columns,
							const t_row_scores *row)
{
	t_choice	choice;
	int			col;
	int			lowest;
	int			digit;
	int			sum;

	col = 0;
	while (row->scores[col] != row->best)
		col++;
	choice.cell = puzzle->tables.line_cells[row->line][col];
	lowest = INT_MAX;
	digit = puzzle->run.size;
	while (--digit >= 0)
	{
		sum = columns->squares[digit][col] + puzzle->tables.place_squares[
			puzzle->run.cur_node->places[row->line][digit]];
		if (puzzle->run.cur_node->cells[choice.cell] >> digit & 1
			&& sum < lowest)
		{
			lowest = sum;
			choice.digit = digit;
		}
	}
	return (choice);
}

t_choice	select_choice(const t_solver_state *puzzle)
{
	t_column_scores	columns;
	t_row_scores	row;
	t_row_scores	best;

	rate_columns(puzzle, &columns);
	row.line = puzzle->run.size;
	rate_row(puzzle, &columns, &row);
	best = row;
	while (++row.line < 2 * puzzle->run.size)
	{
		rate_row(puzzle, &columns, &row);
		if (row.best > best.best)
			best = row;
	}
	return (choose_in_row(puzzle, &columns, &best));
}
