/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   spots.h                                            :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SPOTS_H
# define SPOTS_H
# include "puzzle_structs.h"

/*
** Functions with this attribute, here and in other files of the search, are
** always inlined, because their speed depends on constant arguments or on
** values staying in registers. GCC and Clang understand it.
*/

/* A candidate's layer in a view and its spot there. */
typedef struct s_spot
{
	int	layer;
	int	y;
	int	x;
}		t_spot;

static inline __attribute__((always_inline)) t_spot
	get_spot(t_candidate candidate, int view)
{
	t_spot	spot;

	spot.layer = candidate.at[view];
	spot.y = candidate.at[DIGIT];
	if (view == DIGIT)
		spot.y = candidate.at[ROW];
	spot.x = candidate.at[COLUMN];
	if (view == COLUMN)
		spot.x = candidate.at[ROW];
	return (spot);
}

/* Whether a spot is in the border: 1 for the last row and column of size 9. */
static inline __attribute__((always_inline)) int
	get_part(int y, int x)
{
	return ((y | x) >> 3);
}

#endif
