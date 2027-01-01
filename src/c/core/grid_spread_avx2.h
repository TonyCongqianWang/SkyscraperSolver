/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   grid_spread_avx2.h                                 :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2027/01/01 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2027/01/01 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef GRID_SPREAD_AVX2_H
# define GRID_SPREAD_AVX2_H
# include <immintrin.h>
# include "puzzle_structs.h"
# include "grid_orders_avx2.h"
# include "byte_bits_avx2.h"

/* See grid_bytes.h. This version is for x86-64 with AVX2. */
# define GRID_PARTS 3

typedef t_u8	t_part __attribute__((vector_size(32), may_alias));

/* To each cell the byte of its column or row. */
static inline __attribute__((always_inline)) void
	spread_lines(t_bytes lines, int view, t_part *grid)
{
	__m256i	twice;
	int		i;

	twice = _mm256_broadcastsi128_si256((__m128i)lines);
	i = -1;
	while (++i < GRID_PARTS)
		grid[i] = (t_part)_mm256_shuffle_epi8(twice,
				(__m256i)((const t_part *)g_cell_lines[view])[i]);
}

static inline __attribute__((always_inline)) void
	spread_rows(t_bytes rows, t_part *grid)
{
	spread_lines(rows, ROW, grid);
}

static inline __attribute__((always_inline)) void
	spread_marks(t_bytes rows, t_bytes last_row, t_bytes last_column,
		t_part *marks)
{
	t_part	bits;

	bits = (t_part)_mm256_set1_epi64x(0x8040201008040201LL);
	spread_rows(rows, marks);
	marks[0] = (t_part)((marks[0] & bits) == bits);
	marks[1] = (t_part)((marks[1] & bits) == bits);
	marks[2] = (t_part)_mm256_setr_m128i((__m128i)last_row,
			(__m128i)last_column);
}

/* _mm256_sign_epi8 multiplies with a sign. */
static inline __attribute__((always_inline)) void
	spread_scores(const t_bytes *lines, const t_bytes *signs, t_part *scores)
{
	t_part	bytes[GRID_PARTS];
	int		view;
	int		i;

	spread_lines(lines[COLUMN], COLUMN, scores);
	spread_rows(lines[ROW], bytes);
	i = -1;
	while (++i < GRID_PARTS)
		scores[i] += bytes[i];
	view = -1;
	while (++view < DIGIT)
	{
		spread_lines(signs[view], view, bytes);
		i = -1;
		while (++i < GRID_PARTS)
			scores[i] += (t_part)_mm256_sign_epi8(
					((const __m256i *)g_cell_steps[view])[i],
					(__m256i)bytes[i]);
	}
}

/* Marks are -1 as signed bytes. */
static inline __attribute__((always_inline)) t_bytes
	count_columns(const t_part *marks)
{
	t_part	both;
	t_bytes	sums;
	t_longs	last;

	both = marks[0] + marks[1];
	sums = (t_bytes)_mm256_castsi256_si128((__m256i)both)
		+ (t_bytes)_mm256_extracti128_si256((__m256i)both, 1);
	sums += high_units(sums, sums, LONGS)
		+ (t_bytes)_mm256_castsi256_si128((__m256i)marks[2]);
	last = sum_halves((t_bytes){0}
			- (t_bytes)_mm256_extracti128_si256((__m256i)marks[2], 1));
	last += (t_longs)high_units((t_bytes)last, (t_bytes)last, LONGS);
	return (low_units((t_bytes){0} - sums, (t_bytes)last, LONGS));
}

#endif
