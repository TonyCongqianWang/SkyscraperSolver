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
#include "layer_rows.h"
#include "bit_ops.h"

/*
** Every line is scored, and masked if it is not among the candidates: skipping
** some costs mispredicted jumps. Without shifts by the line, compilers can score
** several at once.
*/
static inline __attribute__((always_inline)) int
	choose_line(const t_solver_state *puzzle)
{
	t_u64	candidates;
	int		best;
	int		ranked;
	int		line;

	candidates = puzzle->run.cur_node->open_clues;
	candidates |= candidates >> CLUE_SHIFT;
	candidates &= puzzle->run.cur_node->unfilled_lines;
	if (!candidates)
		candidates = puzzle->run.cur_node->unfilled_lines;
	best = 0;
	line = -1;
	while (++line < MAX_LINE_COUNT)
	{
		ranked = (int)rank(score_line(puzzle, line), line)
			& -(int)(((t_u32)candidates & puzzle->tables.line_bits[line]) != 0);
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

/* The fewer digits a place has left, the more it is worth. */
static inline __attribute__((always_inline)) int
	score_place(const t_solver_state *puzzle, int line, t_spots spots,
						int place)
{
	return (SCORE_UNIT * (MAX_SIZE - bit_count(get_column(spots, place)))
		+ MAX_SIZE * puzzle->tables.distance_weight
		- get_slope(puzzle, line) * place);
}

/* The place itself outweighs the score of its other line. */
static inline __attribute__((always_inline)) int
	choose_place(const t_solver_state *puzzle, int line,
						t_spots spots, int places)
{
	int		crossing;
	int		place;
	t_u64	best;
	t_u64	ranked;

	crossing = (line < puzzle->run.size) * puzzle->run.size;
	best = 0;
	while (places)
	{
		place = lowest_bit(places);
		places &= places - 1;
		ranked = rank((t_u64)LINE_SCORE_LIMIT
				* score_place(puzzle, line, spots, place)
				+ score_line(puzzle, crossing + place), place);
		if (ranked > best)
			best = ranked;
	}
	return (INDEX_LIMIT - 1 - best % INDEX_LIMIT);
}

t_candidate	select_choice(const t_solver_state *puzzle)
{
	t_candidate	choice;
	t_spots		spots;
	int			line;
	int			view;

	line = choose_line(puzzle);
	view = line >= puzzle->run.size;
	choice.at[view] = line - view * puzzle->run.size;
	choice.at[DIGIT] = highest_bit(get_column(get_unplaced(
					puzzle->run.cur_node, !view), choice.at[view]));
	spots = get_candidates(puzzle->run.cur_node, view, choice.at[view]);
	choice.at[!view] = choose_place(puzzle, line, spots,
			get_row(spots, choice.at[DIGIT]));
	return (choice);
}
