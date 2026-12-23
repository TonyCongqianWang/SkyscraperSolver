/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_support.h                                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/08 12:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/08 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef LINE_SUPPORT_H
# define LINE_SUPPORT_H

# include "puzzle_structs.h"

/*
** Exact support of one line (#85): which positions each height takes in
** some permutation that respects the line's position sets and both clues
** together. Input and output are per height, like the node's line position
** masks: pos_of[h] holds the positions still admitting h, supp[h] the ones
** h occupies in some valid permutation. Heights are placed tallest first,
** so a height is visible from the left exactly when it lands left of every
** taller one, and from the right when it lands right of them. A state is a
** set of occupied positions; fwd and bwd pack the reachable (left count,
** right count) pairs of a state into 64 bits. As the two counts share only
** the tallest building, lc + rc <= size + 1 and a table never needs more
** than 36 bits; clues breaking that bound (or exceeding the size) make the
** line impossible before any table is built. Counts that the free positions
** outside the occupied ones can no longer bring to the clues are dropped
** when a set is expanded, which also keeps the packed pairs from overflowing.
** fwd is zero between calls, so a workspace must start zeroed; bwd is
** written before it is read.
*/

void	line_support_setup(t_line_support *ls, const t_u16 *positions,
			int size, const int *clues);
void	line_support_setup_counts(t_line_support *ls, const int *clues);
int		line_support_forward(t_line_support *ls);
void	line_support_backward(t_line_support *ls);
void	line_support_clear(t_line_support *ls, int count);
int		line_support_solve(t_line_support *ls, const t_u16 *positions,
			int size, const int *clues);

#endif
