/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection.h                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:42 by towang            #+#    #+#             */
/*   Updated: 2026/06/10 11:03:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef NODE_SELECTION_H
# define NODE_SELECTION_H
# include "puzzle_structs.h"

/* Scores are computed SCORE_BLOCK values at a time. */
# define SCORE_BLOCK 8
# define LOWEST_SCORE -32768

typedef struct s_line_scores
{
	t_s16	scores[MAX_N_CONSTR_PAIRS][2 * SCORE_BLOCK];
}	t_line_scores;

/* node_scoring.c */
void	score_lines(const t_node_state *node, t_line_scores *lines);
int		score_cell(const t_node_state *node, const t_line_scores *lines,
			int cell);
int		best_value(const t_node_state *node, const t_line_scores *lines,
			int cell);

/* node_selection.c */
void	init_node_transition(t_node_transition *tr);
int		try_select_transition(t_solver_state *puzzle, t_node_transition *next);

/* selection_lut.c; needs the entropy tables */
void	init_selection_lut(t_solver_state *puzzle, int size);

#endif
