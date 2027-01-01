/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   solution_grid.h                                    :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2027/01/01 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2027/01/01 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SOLUTION_GRID_H
# define SOLUTION_GRID_H
# include "grid_bytes.h"
# include "layer_rows.h"
# include <string.h>

/* The digits of a grid, from 0 to 8, are binary numbers of four bits. */
# define DIGIT_BITS 4

/*
** The cells of a solved node whose digit has a bit. The map of each digit has
** its cells and nothing else: the digit is placed in every row, which cleared
** the rest of the row, outdated candidates included. So it needs no mask.
*/
static inline __attribute__((always_inline)) t_spots
	find_digits(const t_node_state *node, int bit)
{
	t_spots	cells;
	int		digit;

	cells = (t_spots){0, 0};
	digit = -1;
	while (++digit < MAX_SIZE)
	{
		if (!(digit >> bit & 1))
			continue ;
		cells.square |= node->layers[digit][DIGIT];
		cells.border |= node->layers[digit][BORDER] >> BORDER_BITS * DIGIT;
	}
	return (cells);
}

/* All cells at once. The bytes of a cell are added up as in t_grid_bytes. */
static inline __attribute__((always_inline)) void
	join_digits(const t_node_state *node, t_part *grid)
{
	t_part	marks[GRID_PARTS];
	t_spots	cells;
	int		bit;
	int		i;

	memset(grid, 0, sizeof(marks));
	bit = DIGIT_BITS;
	while (--bit >= 0)
	{
		cells = find_digits(node, bit);
		spread_marks((t_bytes)(t_longs){cells.square, 0},
			spread_mask(get_row(cells, MAX_SIZE - 1)),
			spread_mask(get_column(cells, MAX_SIZE - 1)), marks);
		i = -1;
		while (++i < GRID_PARTS)
			grid[i] += grid[i] - marks[i];
	}
}

/*
** The rows one after the other. Eight bytes are always written, and the next
** row covers those that are too many; values has room for the last ones.
*/
static inline __attribute__((always_inline)) void
	copy_grid(const t_node_state *node, int size, t_u8 *values)
{
	t_part	grid[GRID_PARTS];
	t_u8	bytes[GRID_BYTES];
	int		i;

	join_digits(node, grid);
	i = -1;
	while (++i < GRID_PARTS)
		grid[i] += 1;
	memcpy(bytes, grid, sizeof(bytes));
	i = -1;
	while (++i < MAX_SIZE - 1)
	{
		memcpy(values + i * size, bytes + 8 * i, 8);
		if (size == MAX_SIZE)
			values[i * size + MAX_SIZE - 1] = bytes[5 * 16 + i];
	}
	if (size == MAX_SIZE)
		memcpy(values + i * size, bytes + 4 * 16, MAX_SIZE);
}

#endif
