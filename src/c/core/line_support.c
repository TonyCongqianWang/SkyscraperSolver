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
** The digits below the tallest, from the clue on. The side ends at the last
** possible place of the tallest building. If it comes first only itself is
** seen: reach[0] then holds a state that stands for no cells passed. A clue
** of 1 allows nothing else.
*/
static inline void	init_side(const t_solver_state *puzzle, int line,
						t_line_side *side, int is_far)
{
	const t_u8	*cells;
	int			clue;
	int			last;
	int			k;

	cells = puzzle->tables.line_cells[line];
	last = puzzle->run.size - 1;
	clue = puzzle->run.clues[line][is_far];
	side->right_count = ~0ULL;
	if (clue > 1)
		side->right_count = STATE_ONES << (clue - 2);
	side->reach[0] = clue <= 1;
	if (clue == 1)
		side->end = 0;
	k = -1;
	while (++k <= last)
	{
		side->digits[k] = puzzle->run.cur_node->cells[cells[
			k + is_far * (last - 2 * k)]] & ~(1 << last);
		side->support[k] = 0;
		side->needed[k] = 0;
	}
}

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
static inline int	join_places(t_line_support *line, int size, int places)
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

int	find_line_support(const t_solver_state *puzzle, int line,
		t_line_support *result)
{
	int	size;
	int	places;
	int	i;

	size = puzzle->run.size;
	places = puzzle->run.cur_node->places[line][size - 1];
	result->sides[0].end = highest_bit(places);
	result->sides[1].end = size - 1 - lowest_bit(places);
	init_side(puzzle, line, &result->sides[0], 0);
	init_side(puzzle, line, &result->sides[1], 1);
	sweep_out(&result->sides[0], puzzle->tables.digit_states);
	sweep_out(&result->sides[1], puzzle->tables.digit_states);
	places = join_places(result, size, places);
	if (!places)
		return (0);
	sweep_back(&result->sides[0], puzzle->tables.digit_states);
	sweep_back(&result->sides[1], puzzle->tables.digit_states);
	i = -1;
	while (++i < size)
		result->support[i] = result->sides[0].support[i]
			| result->sides[1].support[size - 1 - i]
			| (places >> i & 1) << (size - 1);
	return (1);
}
