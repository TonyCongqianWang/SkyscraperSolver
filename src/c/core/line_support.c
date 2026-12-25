/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_support.c                                     :+:      :+:    :+:   */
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
** The side ends at the last possible place of the tallest building. If it
** comes first only itself is seen: reach[0] then holds a state that stands
** for no cells passed. A clue of 1 allows nothing else.
*/
static inline void	init_side(const t_solver_state *puzzle, int line,
						t_line_side *side, int is_far)
{
	int	clue;

	clue = puzzle->run.clues[line][is_far];
	side->first = is_far * (puzzle->run.size - 2);
	side->step = 1 - 2 * is_far;
	side->right_count = ~0ULL;
	if (clue > 1)
		side->right_count = STATE_ONES << (clue - 2);
	side->reach[0] = clue <= 1;
	if (clue == 1)
		side->end = 0;
	side->support = 0;
	side->needed[0] = 0;
}

/*
** Neither side needs the cell farthest from its clue, which the tallest
** building hides if it is not there itself. So the cells fit a byte: the near
** side leaves out the last cell, the far side the first.
*/
static inline void	init_digits(t_line_support *line, int size,
						const t_u16 *places)
{
	t_u64	near;
	t_u64	far;
	int		i;

	near = 0;
	far = 0;
	i = size - 1;
	while (--i >= 0)
	{
		near = near << 8 | (places[i] & 0xff);
		far = far << 8 | places[i] >> 1;
	}
	line->sides[0].digits = near;
	line->sides[1].digits = far;
}

/* Joins what both sides leave of the digits below the tallest. */
static inline void	gather_support(t_line_support *line, int size,
						const t_u16 *places)
{
	int	left;
	int	i;

	i = -1;
	while (++i < size - 1)
	{
		left = (line->sides[0].support >> 8 * i & 0xff)
			| (line->sides[1].support >> 8 * i & 0xff) << 1;
		line->places[i] = left;
		line->removed |= places[i] & ~left;
	}
}

int	find_line_support(const t_solver_state *puzzle, int line,
		t_line_support *result)
{
	const t_u16	*places;
	int			size;
	int			tallest;

	places = puzzle->run.cur_node->places[line];
	size = puzzle->run.size;
	tallest = places[size - 1];
	result->sides[0].end = highest_bit(tallest);
	result->sides[1].end = size - 1 - lowest_bit(tallest);
	init_digits(result, size, places);
	init_side(puzzle, line, &result->sides[0], 0);
	init_side(puzzle, line, &result->sides[1], 1);
	sweep_out(&result->sides[0]);
	sweep_out(&result->sides[1]);
	result->places[size - 1] = join_places(result, size, tallest);
	if (!result->places[size - 1])
		return (0);
	result->removed = 0;
	if (!result->is_open)
		return (1);
	sweep_back(&result->sides[0]);
	sweep_back(&result->sides[1]);
	result->removed = tallest & ~result->places[size - 1];
	gather_support(result, size, places);
	return (1);
}
