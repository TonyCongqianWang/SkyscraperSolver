/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   grid_sums.h                                        :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2027/01/01 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2027/01/01 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef GRID_SUMS_H
# define GRID_SUMS_H
# include "grid_spread.h"

/* See grid_bytes.h. The sums of the four rows that two parts have, without the
** last column. */
static inline __attribute__((always_inline)) t_ints
	sum_rows(const t_part *values)
{
	t_bytes	sums;

	sums = narrow((t_bytes)sum_halves(values[0]),
			(t_bytes)sum_halves(values[1]), INTS);
	return ((t_ints)sums);
}

/* Of the first eight columns, with the last row. */
static inline __attribute__((always_inline)) t_bytes
	sum_columns(const t_part *values)
{
	t_bytes		none;
	t_shorts	sums;
	int			i;

	none = (t_bytes){0};
	sums = (t_shorts)low_units(values[4], none, BYTES);
	i = -1;
	while (++i < 4)
		sums += (t_shorts)low_units(values[i], none, BYTES)
			+ (t_shorts)high_units(values[i], none, BYTES);
	return ((t_bytes)sums);
}

static inline __attribute__((always_inline)) t_bytes
	join_logs(t_ints first, t_ints second, t_bytes last)
{
	return (narrow(narrow((t_bytes)scale_log(first),
				(t_bytes)scale_log(second), INTS), last, SHORTS));
}

/* The last column and the last row have their nine cells in one part. */
static inline __attribute__((always_inline)) void
	scale_sums(const t_part *values, t_bytes *logs)
{
	t_bytes	none;
	t_bytes	sums;
	t_bytes	last;

	none = (t_bytes){0};
	last = (t_bytes)sum_halves(values[4]);
	sums = (t_bytes)sum_halves(values[5]);
	last = (t_bytes)scale_log((t_ints)low_units(last, sums, LONGS)
			+ (t_ints)high_units(last, sums, LONGS));
	sums = low_units(values[5], none, BYTES);
	logs[ROW] = join_logs(
			sum_rows(values) + (t_ints)low_units(sums, none, SHORTS),
			sum_rows(values + 2) + (t_ints)high_units(sums, none, SHORTS),
			last);
	sums = sum_columns(values);
	logs[COLUMN] = join_logs((t_ints)low_units(sums, none, SHORTS),
			(t_ints)high_units(sums, none, SHORTS),
			high_units(last, last, LONGS));
}

static inline __attribute__((always_inline)) int
	find_largest(const t_part *values)
{
	t_longs	largest;
	t_bytes	bytes;
	t_u64	marks[2];

	largest = (t_longs)max_bytes(max_bytes(max_bytes(values[0], values[1]),
				max_bytes(values[2], values[3])),
			max_bytes(values[4], values[5]));
	largest = (t_longs)max_bytes((t_bytes)largest, high_units(
				(t_bytes)largest, (t_bytes)largest, LONGS));
	largest = (t_longs)max_bytes((t_bytes)largest, (t_bytes)(largest >> 32));
	largest = (t_longs)max_bytes((t_bytes)largest, (t_bytes)(largest >> 16));
	largest = (t_longs)max_bytes((t_bytes)largest, (t_bytes)(largest >> 8));
	bytes = (t_bytes){0} + ((t_bytes)largest)[0];
	marks[0] = get_marks((t_bytes)(values[0] == bytes))
		| get_marks((t_bytes)(values[1] == bytes)) << 16
		| (t_u64)get_marks((t_bytes)(values[2] == bytes)) << 32
		| (t_u64)get_marks((t_bytes)(values[3] == bytes)) << 48;
	marks[1] = get_marks((t_bytes)(values[4] == bytes))
		| get_marks((t_bytes)(values[5] == bytes)) << 16;
	if (marks[0])
		return (lowest_long_bit(marks[0]));
	return (64 + lowest_long_bit(marks[1]));
}

#endif
