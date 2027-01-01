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

/*
** The sign times -2, -2, -1, 0, 0, 0, 1, 2, 2 for the places of a line: half the
** steps from its middle. A part has the first eight places of two rows, or the
** nine of a line.
*/
static inline __attribute__((always_inline)) t_bytes
	take_steps(t_bytes signs, int is_line)
{
	t_bytes	first;
	t_longs	one;
	t_longs	two;

	first = (t_bytes)(t_longs){0xffffff, 0xffffff * !is_line};
	signs = (signs ^ first) - first;
	one = (t_longs){0xffff000000ffffff, 0xffff000000ffffff};
	two = (t_longs){0xff0000000000ffff, 0xff0000000000ffff};
	if (is_line)
	{
		one[1] = 0xff;
		two[1] = 0xff;
	}
	return ((signs & (t_bytes)one) + (signs & (t_bytes)two));
}

/* The steps down the columns are the same for a whole row. */
static inline __attribute__((always_inline)) void
	spread_scores(const t_bytes *lines, const t_bytes *signs, t_part *scores)
{
	t_bytes	across[GRID_PARTS];
	t_bytes	columns;
	t_bytes	down;
	int		i;

	spread_rows(lines[ROW], scores);
	spread_rows(signs[ROW], across);
	columns = low_units(lines[COLUMN], lines[COLUMN], LONGS);
	down = low_units(signs[COLUMN], signs[COLUMN], LONGS);
	scores[0] += columns - down - down;
	scores[1] += columns - low_units(down, (t_bytes){0}, LONGS);
	scores[2] += columns;
	scores[3] += columns + down + low_units((t_bytes){0}, down, LONGS);
	scores[4] += lines[COLUMN] + signs[COLUMN] + signs[COLUMN]
		+ take_steps(across[4], 1);
	scores[5] += repeat_last(lines[COLUMN]) + signs[ROW] + signs[ROW]
		+ take_steps(repeat_last(signs[COLUMN]), 1);
	i = -1;
	while (++i < 4)
		scores[i] += take_steps(across[i], 0);
}

/* Marks are -1 as signed bytes. */
static inline __attribute__((always_inline)) t_bytes
	count_columns(const t_part *marks)
{
	t_bytes	sums;
	t_longs	last;

	sums = marks[0] + marks[1] + marks[2] + marks[3];
	sums += high_units(sums, sums, LONGS) + marks[4];
	last = sum_halves((t_bytes){0} - marks[5]);
	last += (t_longs)high_units((t_bytes)last, (t_bytes)last, LONGS);
	return (low_units((t_bytes){0} - sums, (t_bytes)last, LONGS));
}

#endif
