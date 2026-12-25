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

/* More than twice MAX_SIZE; the index shares a number with the score. */
#define INDEX_LIMIT 32

/*
** The score and, for ties, the index, so that the largest number belongs to
** the best candidate with the lowest index.
*/
static inline t_u64	rank(t_u64 score, int index)
{
	return (score * INDEX_LIMIT + INDEX_LIMIT - 1 - index);
}

static inline int	score_line(const t_solver_state *puzzle, int line)
{
	return (SCORE_UNIT * puzzle->run.cur_node->open_cells[line]
		+ puzzle->run.line_scores[line]);
}

/* Every line is scored and masked: skipping some costs mispredicted jumps. */
static inline int	choose_line(const t_solver_state *puzzle)
{
	t_u32	candidates;
	t_u64	best;
	t_u64	ranked;
	int		line;

	candidates = puzzle->run.cur_node->unfilled_lines;
	if (candidates & puzzle->run.cur_node->open_lines)
		candidates &= puzzle->run.cur_node->open_lines;
	best = 0;
	line = -1;
	while (++line < 2 * puzzle->run.size)
	{
		ranked = rank(score_line(puzzle, line), line)
			& -(t_u64)(candidates >> line & 1);
		if (ranked > best)
			best = ranked;
	}
	return (INDEX_LIMIT - 1 - best % INDEX_LIMIT);
}

/* The digits left in a cell outweigh the score of its other line. */
static inline int	choose_place(const t_solver_state *puzzle, int line,
						int places)
{
	const t_u8	*cells;
	int			crossing;
	int			place;
	t_u64		best;
	t_u64		ranked;

	cells = puzzle->tables.line_cells[line];
	crossing = (line < puzzle->run.size) * puzzle->run.size;
	best = 0;
	while (places)
	{
		place = lowest_bit(places);
		places &= places - 1;
		ranked = rank((t_u64)LINE_SCORE_LIMIT * (MAX_SIZE
					- puzzle->tables.place_counts[
					puzzle->run.cur_node->cells[cells[place]]])
				+ score_line(puzzle, crossing + place), place);
		if (ranked > best)
			best = ranked;
	}
	return (INDEX_LIMIT - 1 - best % INDEX_LIMIT);
}

t_choice	select_choice(const t_solver_state *puzzle)
{
	const t_u16	*places;
	t_choice	choice;
	int			line;

	line = choose_line(puzzle);
	places = puzzle->run.cur_node->places[line];
	choice.digit = puzzle->run.size - 1;
	while (!(places[choice.digit] & (places[choice.digit] - 1)))
		choice.digit--;
	choice.cell = puzzle->tables.line_cells[line][
		choose_place(puzzle, line, places[choice.digit])];
	return (choice);
}
