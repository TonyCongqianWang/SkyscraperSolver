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
	t_u32	best;
	t_u32	ranked;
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
		ranked = (t_u32)rank(score_line(puzzle, line), line)
			& -(t_u32)(candidates >> line & 1);
		if (ranked > best)
			best = ranked;
	}
	return (INDEX_LIMIT - 1 - best % INDEX_LIMIT);
}

/*
** What a step away from the first clue costs: nothing if both clues are open
** or settled, as then the distances to the open ones add up to the same.
*/
static inline __attribute__((always_inline)) int
	get_slope(const t_solver_state *puzzle, int line)
{
	t_u64	open;

	open = puzzle->run.cur_node->open_clues >> line;
	return (puzzle->tables.distance_weight
		* ((int)(open & 1) - (int)(open >> CLUE_SHIFT & 1)));
}

/* The place itself outweighs the score of its other line. */
static inline __attribute__((always_inline)) int
	choose_place(const t_solver_state *puzzle, int view,
						int layer, int places)
{
	int		crossing;
	int		slope;
	int		place;
	t_u64	best;
	t_u64	ranked;

	crossing = (view == COLUMN) * puzzle->run.size;
	slope = get_slope(puzzle, view * puzzle->run.size + layer);
	best = 0;
	while (places)
	{
		place = lowest_bit(places);
		places &= places - 1;
		ranked = rank((t_u64)LINE_SCORE_LIMIT * (SCORE_UNIT * (MAX_SIZE
						- count_digits(puzzle->run.cur_node, view, layer,
							place)) + MAX_SIZE * puzzle->tables.distance_weight
					- slope * place)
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
