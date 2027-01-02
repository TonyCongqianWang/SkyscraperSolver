/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   place_selection.h                                  :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PLACE_SELECTION_H
# define PLACE_SELECTION_H
# include "node_selection.h"
# include "layer_rows.h"
# include "bit_ops.h"

/* The last step of both rules in node_selection.h: the cell for a digit. */

/*
** What a step away from the first clue costs: nothing if both clues are open
** or settled, as then the distances to the open ones add up to the same.
*/
static inline int
	get_slope(const t_solver_state *puzzle, int line)
{
	t_u64	open;

	open = puzzle->run.cur_node->open_clues >> line;
	return (puzzle->tables.distance_weight
		* ((int)(open & 1) - (int)(open >> CLUE_SHIFT & 1)));
}

/* The fewer digits a place has left, the more it is worth. */
static inline int
	score_place(const t_solver_state *puzzle, int line, t_spots spots,
						int place)
{
	return (SCORE_UNIT * (MAX_SIZE - bit_count(get_column(spots, place)))
		+ MAX_SIZE * puzzle->tables.distance_weight
		- get_slope(puzzle, line) * place);
}

/* The place itself outweighs the score of its other line. */
static inline int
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

/* The digit in its best place of the line. */
static inline t_candidate
	place_in_line(const t_solver_state *puzzle, int line, int digit)
{
	t_candidate	choice;
	t_spots		spots;
	int			view;

	view = line >= puzzle->run.size;
	choice.at[view] = line - view * puzzle->run.size;
	choice.at[DIGIT] = digit;
	spots = get_candidates(puzzle->run.cur_node, view, choice.at[view]);
	choice.at[!view] = choose_place(puzzle, line, spots,
			get_row(spots, digit));
	return (choice);
}

#endif
