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
** The digit to try next, in a cell that is not placed. It is the highest digit
** that is not placed everywhere, as tall buildings decide what is visible. Of
** its places the one with the best score is chosen, which is the sum of
**
**   - the priors of the cell for its row and its column: how likely the clues of
**     the line make the digit there (prior_tables.c);
**   - for both lines, minus the logarithm of the summed priors of the places
**     that the digit has left there. With the first term this is how likely the
**     place is among them;
**   - for both lines, 2 for each place that the digit has left there, or 2 in
**     all if there are two. If the choice is right, all others go;
**   - for both lines, 1.5, rounded up, for each place whose other line has only
**     one more, so that this one is known, too;
**   - for both lines, their failures: how often a check found the line
**     impossible, or a choice in it led to a contradiction at once, so that a
**     wrong choice should show soon;
**   - for both lines, if only one clue is open, half of the steps from the
**     middle towards that clue. A tall building near it hides what is behind,
**     so the clue is soon settled.
**
** A score of 4 is a factor of 2 in the priors, and the best one wins. Among
** equals it is the first cell in the order of t_grid_bytes. SCORE_BASE keeps the
** scores above 0. They stay below 256 unless both lines have far more failures
** than the others; then a worse place can win, which only costs time.
*/
# define SCORE_BASE 92

/* failures are counted in units of 1 / SCORE_UNIT. */
# define SCORE_UNIT 1024
# define FAILURE_LIMIT 48

t_candidate	select_choice(const t_solver_state *puzzle);
/* cell_priors.c: the joint priors of every cell, for the clues of a puzzle. */
void		init_cell_priors(t_solver_state *puzzle);
/* line_scores.c */
void		count_failure(t_solver_state *puzzle, int line);

#endif
