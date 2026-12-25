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
static inline __attribute__((always_inline)) void
	init_side(const t_solver_state *puzzle, int line,
						t_line_side *side, int is_far)
{
	int	clue;

	clue = puzzle->run.clues[line][is_far];
	side->first = is_far * (puzzle->run.size - 2);
	side->step = 1 - 2 * is_far;
	side->right_count = ~0ULL;
	if (clue > 1)
		side->right_count = BYTE_ONES << (clue - 2);
	side->reach[0] = clue <= 1;
	if (clue == 1)
		side->end = 0;
	side->support = 0;
	side->needed[0] = 0;
}

/*
** Neither side needs the cell farthest from its clue, which the tallest
** building hides if it is not there itself. So the cells fit a byte: the near
** side leaves out the last cell, the far side the first. Returns the places
** of the tallest building. It has none if other lines checked in the same
** batch took them; then the sides have no end.
*/
static inline __attribute__((always_inline)) int
	init_digits(t_line_support *line, int size)
{
	t_u64	near;
	t_u64	far;
	int		tallest;

	near = line->kept[0];
	far = near >> 1 & LOW_BITS;
	if (size == MAX_SIZE)
	{
		far |= spread_bits(line->kept[1] >> SIDE_SHIFT) << 7;
		tallest = line->kept[1] & ((1 << SIDE_SHIFT) - 1);
	}
	else
	{
		tallest = near >> 8 * (size - 1);
		near &= ~(~0ULL << 8 * (size - 1));
		far &= ~(~0ULL << 8 * (size - 1));
	}
	line->is_fixed = !(tallest & (tallest - 1));
	line->sides[0].digits = near;
	line->sides[1].digits = far;
	if (!tallest)
		return (0);
	line->sides[0].end = highest_bit(tallest);
	line->sides[1].end = size - 1 - lowest_bit(tallest);
	return (tallest);
}

/* Joins what both sides and the tallest building leave of the candidates. */
static inline __attribute__((always_inline)) void
	gather_support(t_line_support *line, int size, int tallest)
{
	t_u64	near;
	t_u64	far;
	t_u64	side;

	near = line->sides[0].support;
	far = line->sides[1].support;
	near |= (far & LOW_BITS) << 1;
	side = tallest;
	if (size == MAX_SIZE)
		side |= (t_u64)gather_bits(far >> 7 & BYTE_ONES) << SIDE_SHIFT;
	else
		near |= (t_u64)tallest << 8 * (size - 1);
	line->has_lost = (line->kept[0] & ~near) || (line->kept[1] & ~side);
	line->kept[0] &= near;
	line->kept[1] &= side;
}

/*
** If the tallest building has one place, a side that may end in any of its
** states only loses repeats of a cell's only digit: not worth the way back.
*/
static inline __attribute__((always_inline)) void
	support_side(t_line_side *side, int is_fixed)
{
	int	first;

	if (!is_fixed || side->needed[side->end] != side->reach[side->end])
	{
		sweep_back(side);
		return ;
	}
	first = side->first;
	if (side->step < 0)
		first -= side->end - 1;
	side->support = side->digits & ((1ULL << side->end) - 1) * BYTE_ONES
		<< first;
}

int	find_line_support(const t_solver_state *puzzle, int line,
		t_line_support *result)
{
	const t_part	*parts;
	int				view;
	int				size;
	int				tallest;

	size = puzzle->run.size;
	view = line >= size;
	parts = puzzle->run.cur_node->parts;
	result->kept[0] = parts[0].layers[view][line - view * size];
	result->kept[1] = parts[1].layers[view][line - view * size];
	result->has_lost = 0;
	tallest = init_digits(result, size);
	if (!tallest)
		return (0);
	init_side(puzzle, line, &result->sides[0], 0);
	init_side(puzzle, line, &result->sides[1], 1);
	sweep_out(&result->sides[0]);
	sweep_out(&result->sides[1]);
	tallest = join_places(result, size, tallest);
	if (!tallest || !result->is_open)
		return (tallest != 0);
	support_side(&result->sides[0], result->is_fixed);
	support_side(&result->sides[1], result->is_fixed);
	gather_support(result, size, tallest);
	return (1);
}
