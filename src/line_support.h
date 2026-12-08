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
** Largest number of position sets on one level: C(9, 4). The level lists and
** the 64-bit count tables (at most (N + 4)^2 / 4 bits) assume N <= 9.
*/
# if MAX_SIZE > 9
#  error "line_support needs wider count tables and level lists above 9"
# endif
# define LS_LEVEL_MAX 126

/*
** Exact support of one line (#85): which heights each position takes in
** some permutation that respects the cell domains and both clues together.
** Heights are placed tallest first, so a height is visible from the left
** exactly when it lands left of every taller one, and from the right when
** it lands right of them. A state is a set of occupied positions; fwd and
** bwd pack the reachable (left count, right count) pairs of a state into
** 64 bits, bit lc * stride + rc, with one guard bit per row. As the two
** counts share only the tallest building, lc + rc <= size + 1 and a table
** never needs more than 42 bits; clues breaking that bound (or exceeding
** the size) make the line impossible before any table is built.
** Tables are cleared lazily: stamp[] marks the sets visited in the current
** call (gen), so a workspace must start zeroed, e.g. in static storage.
*/
typedef struct s_line_support
{
	t_u64			fwd[1 << MAX_SIZE];
	t_u64			bwd[1 << MAX_SIZE];
	unsigned int	stamp[1 << MAX_SIZE];
	short			list[MAX_SIZE + 1][LS_LEVEL_MAX];
	int				count[MAX_SIZE + 1];
	int				pos_of[MAX_SIZE + 1];
	int				dom[MAX_SIZE];
	int				support[MAX_SIZE];
	unsigned int	gen;
	int				size;
	int				has_clue;
	int				impossible;
	int				stride;
	t_u64			valid;
	t_u64			target;
}	t_line_support;

int		line_support_sides(int mask);
void	line_support_setup(t_line_support *ls, const int *dom, int size,
			const int *clues);
int		line_support_forward(t_line_support *ls);
int		line_support_backward(t_line_support *ls);
int		line_support_solve(t_line_support *ls, const int *dom, int size,
			const int *clues);

#endif
