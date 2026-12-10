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
** right count) pairs of a state into 64 bits, bit lc * stride + rc, with one
** guard bit per row. As the two counts share only the tallest building,
** lc + rc <= size + 1 and a table never needs more than 42 bits; clues
** breaking that bound (or exceeding the size) make the line impossible
** before any table is built. Tables are cleared lazily: stamp[] marks the
** sets visited in the current call (gen), so a workspace must start zeroed,
** as the solver state does (t_line_support in puzzle_structs.h).
*/
t_u32	line_support_sides(int mask);
void	line_support_setup(t_line_support *ls, const t_u16 *positions,
			int size, const int *clues);
int		line_support_forward(t_line_support *ls);
int		line_support_backward(t_line_support *ls);
int		line_support_solve(t_line_support *ls, const t_u16 *positions,
			int size, const int *clues);

#endif
