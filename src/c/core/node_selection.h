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
**   (open cells) + failure_weight * (failures)
**
** 1. the line with the best score: much of it is left to settle, or it often
**    contradicted an earlier choice, which should be refuted soon;
** 2. its highest digit that is not placed, as tall buildings decide what is
**    visible;
** 3. the cell for it with the fewest digits left, where the choice is most
**    likely right, and among those the one whose other line scores best.
**
** Remaining ties go to the lowest line and the lowest place. Scores are in units
** of 1 / SCORE_UNIT and at most LINE_SCORE_LIMIT, of which an int holds
** more than MAX_SIZE.
*/
# define SCORE_UNIT 1024
# define LINE_SCORE_LIMIT 134217728

t_choice	select_choice(const t_solver_state *puzzle);

#endif
