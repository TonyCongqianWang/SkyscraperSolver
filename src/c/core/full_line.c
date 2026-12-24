/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   full_line.c                                        :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "line_support.h"
#include "candidates.h"
#include <limits.h>

/*
** From the tallest building down, one is seen if it stands before all taller
** ones. The masks have one place each, so they compare like the places.
*/
static inline int	count_seen(const int *places, int size, int direction)
{
	int	nearest;
	int	seen;
	int	digit;

	nearest = INT_MAX;
	seen = 0;
	digit = size;
	while (--digit >= 0)
	{
		if (places[digit] * direction < nearest)
		{
			nearest = places[digit] * direction;
			seen++;
		}
	}
	return (seen);
}

int	is_full_line_valid(const t_solver_state *puzzle, int line)
{
	const t_u8	*clues;
	int			places[MAX_SIZE];
	int			view;
	int			digit;

	view = line >= puzzle->run.size;
	digit = -1;
	while (++digit < puzzle->run.size)
		places[digit] = get_layer_row(puzzle->run.cur_node, view,
				line - view * puzzle->run.size, digit);
	clues = puzzle->run.clues[line];
	return ((!clues[0]
			|| clues[0] == count_seen(places, puzzle->run.size, 1))
		&& (!clues[1]
			|| clues[1] == count_seen(places, puzzle->run.size, -1)));
}
