/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   grid_sums_avx2.h                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2027/01/01 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2027/01/01 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef GRID_SUMS_AVX2_H
# define GRID_SUMS_AVX2_H
# include "grid_spread_avx2.h"

/* scale_log of eight numbers, and of one more as byte 8. */
static inline __attribute__((always_inline)) t_bytes
	scale_line_sums(__m256i sums, t_bytes last)
{
	__m256i	logs;

	sums = _mm256_or_si256(sums, _mm256_set1_epi32(1));
	logs = _mm256_castps_si256(_mm256_cvtepi32_ps(sums));
	logs = _mm256_sub_epi32(_mm256_srli_epi32(logs, 21),
			_mm256_set1_epi32(4 * 127));
	return (narrow(narrow((t_bytes)_mm256_castsi256_si128(logs),
				(t_bytes)_mm256_extracti128_si256(logs, 1), INTS),
			last, SHORTS));
}

/* See grid_bytes.h. The sums of the first eight rows and columns. */
static inline __attribute__((always_inline)) __m256i
	sum_rows(const t_part *values)
{
	__m256i	sums;

	sums = _mm256_packs_epi32(
			_mm256_sad_epu8((__m256i)values[0], _mm256_setzero_si256()),
			_mm256_sad_epu8((__m256i)values[1], _mm256_setzero_si256()));
	return (_mm256_add_epi32(_mm256_permute4x64_epi64(sums, 0xd8),
			_mm256_cvtepu8_epi32(_mm256_extracti128_si256(
					(__m256i)values[2], 1))));
}

static inline __attribute__((always_inline)) __m256i
	sum_columns(const t_part *values)
{
	const __m256i	none = _mm256_setzero_si256();
	__m256i			sums;
	__m128i			half;

	sums = _mm256_add_epi16(_mm256_add_epi16(
				_mm256_unpacklo_epi8((__m256i)values[0], none),
				_mm256_unpackhi_epi8((__m256i)values[0], none)),
			_mm256_add_epi16(
				_mm256_unpacklo_epi8((__m256i)values[1], none),
				_mm256_unpackhi_epi8((__m256i)values[1], none)));
	half = _mm_add_epi16(_mm256_castsi256_si128(sums),
			_mm256_extracti128_si256(sums, 1));
	half = _mm_add_epi16(half, _mm_cvtepu8_epi16(
				_mm256_castsi256_si128((__m256i)values[2])));
	return (_mm256_cvtepu16_epi32(half));
}

/* The last column and the last row have their nine cells in one half. */
static inline __attribute__((always_inline)) void
	scale_sums(const t_part *values, t_bytes *logs)
{
	__m256i	sums;
	t_bytes	last;

	sums = _mm256_sad_epu8((__m256i)values[2], _mm256_setzero_si256());
	sums = _mm256_add_epi32(sums, _mm256_srli_si256(sums, 8));
	last = (t_bytes)scale_log((t_ints)_mm_unpacklo_epi64(
				_mm256_castsi256_si128(sums),
				_mm256_extracti128_si256(sums, 1)));
	logs[ROW] = scale_line_sums(sum_rows(values), last);
	logs[COLUMN] = scale_line_sums(sum_columns(values),
			high_units(last, last, LONGS));
}

/* _mm_minpos_epu16 finds the smallest short. */
static inline __attribute__((always_inline)) int
	find_largest(const t_part *values)
{
	__m256i	largest;
	__m128i	least;
	t_u64	marks;

	largest = _mm256_max_epu8(_mm256_max_epu8((__m256i)values[0],
				(__m256i)values[1]), (__m256i)values[2]);
	least = ~_mm_max_epu8(_mm256_castsi256_si128(largest),
			_mm256_extracti128_si256(largest, 1));
	least = _mm_minpos_epu16(_mm_min_epu8(least, _mm_srli_epi16(least, 8)));
	largest = _mm256_broadcastb_epi8(~least);
	marks = (t_u32)_mm256_movemask_epi8(
			_mm256_cmpeq_epi8((__m256i)values[0], largest))
		| (t_u64)(t_u32)_mm256_movemask_epi8(
			_mm256_cmpeq_epi8((__m256i)values[1], largest)) << 32;
	if (marks)
		return (lowest_long_bit(marks));
	marks = (t_u32)_mm256_movemask_epi8(
			_mm256_cmpeq_epi8((__m256i)values[2], largest));
	return (64 + lowest_long_bit(marks));
}

#endif
