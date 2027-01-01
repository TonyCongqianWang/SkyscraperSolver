/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   clue_tables.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "size_tables.h"
#include "clue_check.h"
#include <string.h>

/* Whether the clue allows so many cells before the tallest building. */
static int	is_side_possible(t_clue_side *side, int size)
{
	side->lost = 0;
	if (side->cell_count == 0)
		return (side->clue <= 1);
	side->digits = (BYTE_ONES >> 8 * (MAX_SIZE - size))
		* ((1ULL << side->cell_count) - 1);
	if (side->clue < 2)
		return (side->clue == 0);
	return (check_clue(side));
}

/*
** What a clue leaves of the empty cells up to the tallest building. That one
** has the last cell, which stays empty if the side is impossible.
*/
static void	init_side_digits(t_u16 (*digits)[MAX_SIZE][MAX_SIZE], int size)
{
	t_clue_side	side;
	int			i;
	int			cell;

	side.first = 0;
	side.step = 1;
	i = -1;
	while (++i < (size + 1) * size)
	{
		side.clue = i / size;
		side.cell_count = i % size;
		if (!is_side_possible(&side, size))
			continue ;
		digits[side.clue][side.cell_count][side.cell_count] = 1 << (size - 1);
		cell = -1;
		while (++cell < side.cell_count)
			digits[side.clue][side.cell_count][cell] = gather_bits(
					(side.digits & ~side.lost) >> cell & BYTE_ONES);
	}
}

/* Adds what both sides leave if the tallest building has this place. */
static void	add_sides(t_u16 *digits, const t_u16 (*first)[MAX_SIZE],
				const t_u16 (*last)[MAX_SIZE], int counts[2])
{
	int	cell;

	if (!first[counts[0]][counts[0]] || !last[counts[1]][counts[1]])
		return ;
	cell = -1;
	while (++cell <= counts[0])
		digits[cell] |= first[counts[0]][cell];
	cell = -1;
	while (++cell < counts[1])
		digits[counts[0] + counts[1] - cell] |= last[counts[1]][cell];
}

/*
** A clue of size fixes the whole line. A 1 fixes the tallest building
** at its end, so an opposite 2 fixes the second tallest at the other
** end. The initial domains already enforce all three cases.
*/
static t_u64	active_clues(int first, int last, int size)
{
	return ((t_u64)(first > 1 && first != size && !(first == 2 && last == 1))
		| (t_u64)(last > 1 && last != size && !(last == 2 && first == 1))
		<< CLUE_SHIFT);
}

/* For every pair of clues and every place of the tallest building. */
void	init_clue_digits(t_size_tables *tables, int size)
{
	t_u16	digits[MAX_SIZE + 1][MAX_SIZE][MAX_SIZE];
	int		pair;
	int		place;
	int		first;
	int		last;

	memset(digits, 0, sizeof(digits));
	memset(tables->clue_digits, 0, sizeof(tables->clue_digits));
	init_side_digits(digits, size);
	pair = -1;
	while (++pair < (size + 1) * (size + 1))
	{
		first = pair / (size + 1);
		last = pair % (size + 1);
		tables->active_clues[first][last] = active_clues(first, last, size);
		place = -1;
		while (++place < size)
			add_sides(tables->clue_digits[first][last],
				(const t_u16 (*)[MAX_SIZE])digits[first],
				(const t_u16 (*)[MAX_SIZE])digits[last],
				(int [2]){place, size - 1 - place});
	}
}
