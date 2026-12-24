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
** 3. the cell for it with the fewest digits left, where the choice is most
**    likely right, and among those the one whose other line scores best.
**
** Remaining ties go to the lowest line and the lowest place. Scores are in units
** of 1 / SCORE_UNIT, never negative and below LINE_SCORE_LIMIT.
*/
# define SCORE_UNIT 1024
# define LINE_SCORE_LIMIT 134217728

t_candidate	select_choice(const t_solver_state *puzzle);
/* line_scores.c: the scores without the open cells. */
void		init_line_scores(t_solver_state *puzzle);
void		count_failure(t_solver_state *puzzle, int line);

#endif
