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
#include "candidates.h"
#include "bit_ops.h"

/* More than twice MAX_SIZE; the index shares a number with the score. */
#define INDEX_LIMIT 32

/*
** The score and, for ties, the index, so that the largest number belongs to
** the best candidate with the lowest index.
*/
static inline __attribute__((always_inline)) t_u64
	rank(t_u64 score, int index)
{
	return (score * INDEX_LIMIT + INDEX_LIMIT - 1 - index);
}

static inline __attribute__((always_inline)) int
	score_line(const t_solver_state *puzzle, int line)
{
	return (SCORE_UNIT * puzzle->run.cur_node->open_cells[line]
		+ puzzle->run.line_scores[line]);
}

/* Every line is scored and masked: skipping some costs mispredicted jumps. */
static inline __attribute__((always_inline)) int
	choose_line(const t_solver_state *puzzle)
{
	t_u64	candidates;
	t_u64	best;
	t_u64	ranked;
	int		line;

	candidates = puzzle->run.cur_node->open_clues;
	candidates |= candidates >> CLUE_SHIFT;
	candidates &= puzzle->run.cur_node->unfilled_lines;
	if (!candidates)
		candidates = puzzle->run.cur_node->unfilled_lines;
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
static inline __attribute__((always_inline)) int
	choose_place(const t_solver_state *puzzle, int view,
						int layer, int places)
{
	int		crossing;
	int		place;
	t_u64	best;
	t_u64	ranked;

	crossing = (view == COLUMN) * puzzle->run.size;
	best = 0;
	while (places)
	{
		place = lowest_bit(places);
		places &= places - 1;
		ranked = rank((t_u64)LINE_SCORE_LIMIT * (MAX_SIZE
					- count_digits(puzzle->run.cur_node, view, layer, place))
				+ score_line(puzzle, crossing + place), place);
		if (ranked > best)
			best = ranked;
	}
	return (INDEX_LIMIT - 1 - best % INDEX_LIMIT);
}

t_candidate	select_choice(const t_solver_state *puzzle)
{
	int	line;
	int	view;
	int	layer;
	int	digit;
	int	place;

	line = choose_line(puzzle);
	view = line >= puzzle->run.size;
	layer = line - view * puzzle->run.size;
	digit = highest_bit(get_unplaced_digits(puzzle->run.cur_node, view, layer));
	place = choose_place(puzzle, view, layer,
			get_layer_row(puzzle->run.cur_node, view, layer, digit));
	if (view == COLUMN)
		return ((t_candidate){{layer, place, digit}});
	return ((t_candidate){{place, layer, digit}});
}
