/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_interval.h                                    :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:42 by towang            #+#    #+#             */
/*   Updated: 2026/06/10 11:03:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef LINE_INTERVAL_H
# define LINE_INTERVAL_H
# include "puzzle_structs.h"

/*
** Interval relaxation of line support, for lines with many candidates. The
** exact kernel (line_support.h) places the heights tallest first and keeps
** the set of occupied positions; here a state is only the leftmost and the
** rightmost occupied position and the number of placed heights. That is all
** the visibility counts need: the next height is seen from the left when it
** lands left of the interval, from the right when it lands right of it, and
** is hidden inside it. What is lost is which positions inside are taken, so
** a hidden height may share one with a taller height; only the width of the
** interval is checked against the number of heights. The support is thus a
** superset of the exact one: it never removes a valid candidate, and its
** cost depends only on the size, not on the number of candidates.
**
** Level k holds the intervals after placing the k tallest heights, by width
** (rightmost - leftmost position) and by lane, the leftmost position. A
** cell is a set of (left, right) count pairs that can still reach the clues,
** bit (left - 1) * right clue + (right - 1); a side without a clue is not
** counted. The lane loops run over constant blocks so that the compiler
** vectorizes them.
*/

/*
** State of one solve. open[width][lane] holds the pairs an interval may
** have; alive the ones, at the level reached by the backward pass, that
** lead to a full line; allowed[height][p] is a full mask when the height may
** take p; steps the packed distance of one more visible height per side. The
** rest belongs to the pass over one height, with those positions, and width
** is the current row's. shares_right[p] and shares_left[p] gather the pairs
** of the intervals seen so far that end or start at p. The backward pass
** records where the height lands: landed_left and landed_right by the new
** end, landed_inside by lane for a hidden height.
*/
typedef struct s_interval_solve
{
	t_u32	open[MAX_SIZE][INTERVAL_LANES];
	t_u32	alive[MAX_SIZE][INTERVAL_LANES];
	t_u32	allowed[MAX_SIZE + 1][2 * INTERVAL_LANES];
	int		steps[2];
	int		height;
	int		width;
	t_u32	positions;
	t_u32	shares_right[2 * INTERVAL_LANES];
	t_u32	shares_left[2 * INTERVAL_LANES];
	t_u32	landed_left[INTERVAL_LANES];
	t_u32	landed_right[2 * INTERVAL_LANES];
	t_u32	landed_inside[INTERVAL_LANES];
}	t_interval_solve;

/* Bit p, and the positions strictly inside an interval by width and lane. */
extern const t_u32	g_position_bits[2 * INTERVAL_LANES];
extern const t_u32	g_interval_inside[MAX_SIZE][INTERVAL_LANES];

/* The interval support in supp; 0 when no placement satisfies the clues. */
int		line_interval_solve(t_line_support *ls, const int *clues);
int		line_interval_forward(t_line_support *ls, t_interval_solve *is);
void	line_interval_backward(t_line_support *ls, t_interval_solve *is);

#endif
