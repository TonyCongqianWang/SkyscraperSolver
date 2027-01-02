/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection.h                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef NODE_SELECTION_H
# define NODE_SELECTION_H
# include "puzzle_structs.h"

/*
** The digit to try next, in a cell that is not placed. It is chosen in three
** steps, the first by the score of a line,
**
**   (open cells) + failure_weight * (failures) - clue_weight * (clue sum)
**
** 1. the line with the best score: much of it is left to settle, or it often
**    failed: its check found no completion, or a choice in it led to a
**    contradiction at once, so a wrong choice should show soon. Lines whose
**    clues are sure to be met only count when no others are left;
** 2. its highest digit that is not placed, as tall buildings decide what is
**    visible;
** 3. the cell for it with the least
**
**      (digits left) + distance_weight * (steps to the clue that is open),
**
**    where the choice is most likely right and soon settles the clue: a tall
**    building hides what is behind it. If both or none of the clues are open,
**    only the digits count. Among equals the one whose other line scores best.
**
** Remaining ties go to the lowest line and the lowest place. Scores are in units
** of 1 / SCORE_UNIT, never negative and below LINE_SCORE_LIMIT, so that the rank
** of a line fits an int.
**
** This rule needs few guesses if most of them are right. After the dead ends of
** a first attempt (restarts.h) the puzzle is hard: most guesses are in branches
** that prove wrong, which should be few and small. hard_selection.c then
** replaces the first two steps. Among the HARD_DIGITS highest digits that are
** not placed everywhere it takes the line and the digit with the highest
**
**   (digit) - (places for it in the line) + (score) / HARD_SCORE_SHARE,
**
** where the score leaves out the open cells. Ties go to the higher digit.
*/
# define SCORE_UNIT 1024
# define LINE_SCORE_LIMIT 67108864
# define HARD_DIGITS 2
# define HARD_SCORE_SHARE 5

/* More than twice MAX_SIZE; the index shares a number with the score. */
# define INDEX_LIMIT 32

/*
** The score and, for ties, the index, so that the largest number belongs to
** the best candidate with the lowest index.
*/
static inline t_u64
	rank(t_u64 score, int index)
{
	return (score * INDEX_LIMIT + INDEX_LIMIT - 1 - index);
}

/* A line's score, with the open cells. */
static inline int
	score_line(const t_solver_state *puzzle, int line)
{
	return (SCORE_UNIT * puzzle->run.cur_node->open_cells[line]
		+ puzzle->run.line_scores[line]);
}

t_candidate	select_choice(const t_solver_state *puzzle);
t_candidate	select_hard_choice(const t_solver_state *puzzle);
/* line_scores.c: the scores without the open cells. */
void		init_line_scores(t_solver_state *puzzle);
void		count_failure(t_solver_state *puzzle, int line);

#endif
