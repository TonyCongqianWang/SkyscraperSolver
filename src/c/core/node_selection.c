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
#include "bit_ops.h"
#include <limits.h>

static inline int	score_line(const t_solver_state *puzzle, int line)
{
	return (SCORE_UNIT * puzzle->run.cur_node->open_cells[line]
		+ puzzle->tables.failure_weight * puzzle->run.failures[line]);
}

static inline int	choose_line(const t_solver_state *puzzle)
{
	int	best;
	int	chosen;
	int	score;
	int	line;

	best = -1;
	chosen = 0;
	line = -1;
	while (++line < 2 * puzzle->run.size)
	{
		score = score_line(puzzle, line);
		if (score > best && puzzle->run.cur_node->open_cells[line])
		{
			best = score;
			chosen = line;
		}
	}
	return (chosen);
}

static inline int	choose_digit(const t_solver_state *puzzle, int line)
{
	const t_u16	*places;
	int			digit;

	places = puzzle->run.cur_node->places[line];
	digit = puzzle->run.size - 1;
	while (!(places[digit] & (places[digit] - 1)))
		digit--;
	return (digit);
}

/* The digits left in a cell outweigh the score of its other line. */
static inline int	choose_cell(const t_solver_state *puzzle, int line,
						int places)
{
	const t_u8	*cells;
	int			crossing;
	int			best;
	int			chosen;
	int			score;

	cells = puzzle->tables.line_cells[line];
	crossing = (line < puzzle->run.size) * puzzle->run.size;
	best = INT_MIN;
	chosen = 0;
	while (places)
	{
		score = score_line(puzzle, crossing + lowest_bit(places))
			- LINE_SCORE_LIMIT * puzzle->tables.place_counts[
			puzzle->run.cur_node->cells[cells[lowest_bit(places)]]];
		if (score > best)
		{
			best = score;
			chosen = cells[lowest_bit(places)];
		}
		places &= places - 1;
	}
	return (chosen);
}

t_choice	select_choice(const t_solver_state *puzzle)
{
	t_choice	choice;
	int			line;

	line = choose_line(puzzle);
	choice.digit = choose_digit(puzzle, line);
	choice.cell = choose_cell(puzzle, line,
			puzzle->run.cur_node->places[line][choice.digit]);
	return (choice);
}
