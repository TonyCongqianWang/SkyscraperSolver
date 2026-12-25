/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   candidates.h                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef CANDIDATES_H
# define CANDIDATES_H
# include "puzzle_structs.h"

/*
** candidates.c: places a candidate, which removes all others from its cell and
** its digit from the column and the row.
*/
void	place_candidate(t_solver_state *puzzle, t_candidate candidate);
/*
** layer_rows.c: row y of a layer as a mask, and for a column or a row of the
** grid how many digits its cell at x has left.
*/
int		get_layer_row(const t_node_state *node, int view, int layer,
			int y);
int		count_digits(const t_node_state *node, int view, int layer,
			int x);
/* The lines of the other direction that still have to get digit y. */
int		get_unplaced_places(const t_node_state *node, int view, int y);
/* The digits a column or a row still has to get. */
int		get_unplaced_digits(const t_node_state *node, int view,
			int layer);
/*
** singles.c: places all candidates that are the only one of their cell or of
** their digit in a line, until there are none; 0 on a contradiction.
*/
int		place_singles(t_solver_state *puzzle);

#endif
