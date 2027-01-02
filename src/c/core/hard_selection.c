/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   hard_selection.c                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "node_selection.h"
#include "place_selection.h"

/* Never 0, as a digit has at most MAX_SIZE places. */
static inline int
	score_few(const t_solver_state *puzzle, int line, int digit, int places)
{
	return (SCORE_UNIT * (MAX_SIZE + 1 - bit_count(places) + digit)
		+ puzzle->run.line_scores[line] / HARD_SCORE_SHARE);
}

/* The best line for a digit, with its score; 0 if it is placed everywhere. */
static inline t_u64
	rank_digit(const t_solver_state *puzzle, int digit)
{
	t_spots	spots;
	t_u64	best;
	t_u64	ranked;
	int		line;
	int		places;

	spots = get_candidates(puzzle->run.cur_node, DIGIT, digit);
	best = 0;
	line = -1;
	while (++line < 2 * puzzle->run.size)
	{
		if (line < puzzle->run.size)
			places = get_column(spots, line);
		else
			places = get_row(spots, line - puzzle->run.size);
		if (!places)
			continue ;
		ranked = rank(score_few(puzzle, line, digit, places), line);
		if (ranked > best)
			best = ranked;
	}
	return (best);
}

/* Only large searches get here, so it stays out of the way of the others. */
t_candidate	__attribute__((noinline, cold))
	select_hard_choice(t_solver_state *puzzle)
{
	t_u64	best;
	t_u64	ranked;
	int		chosen;
	int		digit;
	int		left;

	best = 0;
	chosen = 0;
	left = HARD_DIGITS;
	digit = puzzle->run.size;
	while (left && --digit >= 0)
	{
		work_add(&puzzle->work, WORK_HARD_SELECTION_LINE,
			2 * puzzle->run.size);
		ranked = rank_digit(puzzle, digit);
		left -= ranked != 0;
		if (ranked / INDEX_LIMIT > best / INDEX_LIMIT)
		{
			best = ranked;
			chosen = digit;
		}
	}
	return (place_in_line(puzzle, INDEX_LIMIT - 1 - best % INDEX_LIMIT,
			chosen));
}
