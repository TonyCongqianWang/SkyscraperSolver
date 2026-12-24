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
	return (puzzle->tables.open_weight * puzzle->run.cur_node->open_cells[line]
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
	int	fewest;
	int	chosen;
	int	count;
	int	digit;

	fewest = INT_MAX;
	chosen = 0;
	digit = puzzle->run.size;
	while (--digit >= 0)
	{
		count = puzzle->tables.place_counts[
			puzzle->run.cur_node->places[line][digit]];
		if (count > 1 && count < fewest)
		{
			fewest = count;
			chosen = digit;
		}
	}
	return (chosen);
}

static inline int	choose_place(const t_solver_state *puzzle, int line,
						int digit)
{
	int	places;
	int	crossing;
	int	best;
	int	chosen;
	int	score;

	places = puzzle->run.cur_node->places[line][digit];
	best = INT_MIN;
	chosen = 0;
	while (places)
	{
		crossing = (line < puzzle->run.size) * puzzle->run.size
			+ lowest_bit(places);
		score = puzzle->tables.place_counts[
			puzzle->run.cur_node->places[crossing][digit]];
		score = score_line(puzzle, crossing) - SCORE_UNIT * score * score;
		if (score > best)
		{
			best = score;
			chosen = lowest_bit(places);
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
	choice.cell = puzzle->tables.line_cells[line][
		choose_place(puzzle, line, choice.digit)];
	return (choice);
}
