/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   byte_bits_avx2.h                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2027/01/01 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2027/01/01 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef BYTE_BITS_AVX2_H
# define BYTE_BITS_AVX2_H
# include <immintrin.h>
# include "byte_vectors.h"

/* The functions of byte_bits.h with _mm_shuffle_epi8, which looks up bytes. */

static inline __attribute__((always_inline)) t_bytes
	spread_mask(t_u32 mask)
{
	t_bytes	bits;
	t_bytes	bytes;

	bits = (t_bytes)((t_longs){0} + 0x8040201008040201ULL);
	bytes = (t_bytes)_mm_shuffle_epi8(_mm_cvtsi32_si128((int)mask),
			(__m128i)(t_longs){0, BYTE_ONES});
	return ((t_bytes)((bytes & bits) == bits));
}

static inline __attribute__((always_inline)) t_bytes
	repeat_last(t_bytes bytes)
{
	return ((t_bytes)_mm_shuffle_epi8((__m128i)bytes, _mm_set1_epi8(8)));
}

/* The number of bits in each half of a byte. */
static inline __attribute__((always_inline)) t_bytes
	count_bits(t_bytes bytes)
{
	const __m128i	counts = (__m128i)(t_bytes){
		0, 1, 1, 2, 1, 2, 2, 3, 1, 2, 2, 3, 2, 3, 3, 4};
	t_bytes			high;

	high = (t_bytes)((t_longs)bytes >> 4) & 15;
	bytes &= 15;
	return ((t_bytes)_mm_shuffle_epi8(counts, (__m128i)bytes)
		+ (t_bytes)_mm_shuffle_epi8(counts, (__m128i)high));
}

#endif
