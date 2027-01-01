/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   grid_spread.h                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2027/01/01 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2027/01/01 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef GRID_SPREAD_H
# define GRID_SPREAD_H
# include "puzzle_structs.h"
# include "byte_bits.h"

/* See grid_bytes.h. This version is for targets without AVX2. */
# define GRID_PARTS 6

typedef t_bytes	t_part;

/* To each cell the byte of its row. */
static inline __attribute__((always_inline)) void
	spread_rows(t_bytes rows, t_part *grid)
{
	t_bytes	twice;
	t_bytes	low;
	t_bytes	high;

	twice = low_units(rows, rows, BYTES);
	low = low_units(twice, twice, SHORTS);
	high = high_units(twice, twice, SHORTS);
	grid[0] = low_units(low, low, INTS);
	grid[1] = high_units(low, low, INTS);
	grid[2] = low_units(high, high, INTS);
	grid[3] = high_units(high, high, INTS);
	grid[4] = repeat_last(rows);
	grid[5] = rows;
}

static inline __attribute__((always_inline)) void
	spread_marks(t_bytes rows, t_bytes last_row, t_bytes last_column,
		t_part *marks)
{
	t_bytes	bits;
	int		i;

	bits = (t_bytes)((t_longs){0} + 0x8040201008040201ULL);
	spread_rows(rows, marks);
	i = -1;
	while (++i < 4)
		marks[i] = (t_bytes)((marks[i] & bits) == bits);
	marks[4] = last_row;
	marks[5] = last_column;
}

#endif
