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
**   open_weight * (open cells) + failure_weight * (failures)
**
** 1. the line with the best score: much of it is left to settle, or it often
**    contradicted an earlier choice, which should be refuted soon;
** 2. its digit with the fewest places left, so that both outcomes of the
**    choice settle something;
** 3. the place of that digit whose crossing line has the best score less
**    (places of the digit in that line)^2.
**
** Ties go to the lowest line, the highest digit and the lowest place. Scores
** are in units of 1 / SCORE_UNIT.
*/
# define SCORE_UNIT 64

t_choice	select_choice(const t_solver_state *puzzle);

#endif
