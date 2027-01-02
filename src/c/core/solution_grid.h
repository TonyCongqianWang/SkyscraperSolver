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
# include "puzzle_structs.h"
# include "vector/vectors.h"
# include <string.h>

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

/*
** The rows one after the other. Eight bytes are always written, and the next
** row covers those that are too many; values has room for the last ones.
*/
static inline __attribute__((always_inline)) void
	copy_grid(const t_node_state *node, int size, t_u8 *values)
{
	t_spots	cells[DIGIT_BITS];
	t_u8	grid[GRID_BYTES];
	int		i;

	i = -1;
	while (++i < DIGIT_BITS)
		cells[i] = find_digits(node, i);
	join_digits(cells, grid);
	i = -1;
	while (++i < MAX_SIZE - 1)
	{
		memcpy(values + i * size, grid + 8 * i, 8);
		if (size == MAX_SIZE)
			values[i * size + MAX_SIZE - 1] = grid[LAST_COLUMN_BYTES + i];
	}
	if (size == MAX_SIZE)
		memcpy(values + i * size, grid + LAST_ROW_BYTES, MAX_SIZE);
}

#endif
