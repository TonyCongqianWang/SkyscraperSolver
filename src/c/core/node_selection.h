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
** The digit to try next, in a cell that is not placed. The score of a digit
** in a cell prefers digits with few places left in the cell's lines, lines
** with many candidates left and lines that often could not be completed. For
** each of the cell's two lines it adds
**
**   weight * (candidates) + failure_weight * (failures)
**       - (places of the digit)^2
**
** The failures lead the search back to the lines that contradict an early
** choice, which would otherwise be refuted again and again below it.
** The best score wins, then the lowest cell, then the highest digit. Scores
** are in units of 1 / SCORE_UNIT.
*/
# define SCORE_UNIT 64

/*
** The part of the scores that comes from the columns: squares[digit][column]
** and the columns' own terms.
*/
typedef struct s_column_scores
{
	t_u8	squares[MAX_SIZE][RATED_CELLS];
	t_s16	weights[RATED_CELLS];
}	t_column_scores;

/* The best score of each cell of the row line, and the row's best. */
typedef struct s_row_scores
{
	t_s16	scores[RATED_CELLS];
	t_s16	best;
	int		line;
}	t_row_scores;

/* score_rows.c */
void		rate_columns(const t_solver_state *puzzle,
				t_column_scores *columns);
void		rate_row(const t_solver_state *puzzle,
				const t_column_scores *columns, t_row_scores *row);
/* node_selection.c */
t_choice	select_choice(const t_solver_state *puzzle);

#endif
