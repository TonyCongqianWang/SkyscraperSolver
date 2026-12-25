/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_join.c                                        :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "line_support.h"
#include "bit_ops.h"

/*
** Joins the sides with the tallest building at place, which leaves other
** cells to the far side. The second tallest is the tallest of one of them.
** Returns whether the line can be completed so.
*/
static inline int	join_sides(t_line_support *line, int place, int other,
						t_u64 second)
{
	t_line_side	*sides;
	t_u64		near;
	t_u64		far;

	sides = line->sides;
	if (place > sides[0].end || other > sides[1].end)
	{
		line->is_open = 1;
		return (0);
	}
	near = sides[0].reach[place] & sides[0].right_count;
	far = sides[1].reach[other] & sides[1].right_count;
	line->is_open |= !near || !far || near != sides[0].reach[place]
		|| far != sides[1].reach[other];
	sides[0].needed[place] = near & ((second & -(t_u64)(far != 0))
			| (~second & -(t_u64)((far & second) != 0)));
	sides[1].needed[other] = far & ((second & -(t_u64)(near != 0))
			| (~second & -(t_u64)((near & second) != 0)));
	return (sides[0].needed[place] != 0);
}

/* The places of the tallest building that allow a completion, as a mask. */
int	join_places(t_line_support *line, int size, int places)
{
	t_u64	second;
	int		found;
	int		place;

	second = 0xff;
	if (size > 2)
		second <<= 8 * (size - 2);
	found = 0;
	line->is_open = 0;
	while (places)
	{
		place = lowest_bit(places);
		places &= places - 1;
		found |= join_sides(line, place, size - 1 - place, second) << place;
	}
	return (found);
}
