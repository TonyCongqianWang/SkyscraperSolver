/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   byte_vectors_sse2.h                                :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2027/01/01 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2027/01/01 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef BYTE_VECTORS_SSE2_H
# define BYTE_VECTORS_SSE2_H
# include <emmintrin.h>
# include "byte_types.h"
# include "bit_ops.h"

/* The functions of byte_vectors.h for x86-64. */

static inline __attribute__((always_inline)) t_bytes
	low_units(t_bytes a, t_bytes b, int unit)
{
	if (unit == BYTES)
		return ((t_bytes)_mm_unpacklo_epi8((__m128i)a, (__m128i)b));
	if (unit == SHORTS)
		return ((t_bytes)_mm_unpacklo_epi16((__m128i)a, (__m128i)b));
	if (unit == INTS)
		return ((t_bytes)_mm_unpacklo_epi32((__m128i)a, (__m128i)b));
	return ((t_bytes)_mm_unpacklo_epi64((__m128i)a, (__m128i)b));
}

static inline __attribute__((always_inline)) t_bytes
	high_units(t_bytes a, t_bytes b, int unit)
{
	if (unit == BYTES)
		return ((t_bytes)_mm_unpackhi_epi8((__m128i)a, (__m128i)b));
	if (unit == SHORTS)
		return ((t_bytes)_mm_unpackhi_epi16((__m128i)a, (__m128i)b));
	if (unit == INTS)
		return ((t_bytes)_mm_unpackhi_epi32((__m128i)a, (__m128i)b));
	return ((t_bytes)_mm_unpackhi_epi64((__m128i)a, (__m128i)b));
}

static inline __attribute__((always_inline)) t_bytes
	narrow(t_bytes a, t_bytes b, int unit)
{
	if (unit == INTS)
		return ((t_bytes)_mm_packs_epi32((__m128i)a, (__m128i)b));
	return ((t_bytes)_mm_packus_epi16((__m128i)a, (__m128i)b));
}

static inline __attribute__((always_inline)) t_bytes
	max_bytes(t_bytes a, t_bytes b)
{
	return ((t_bytes)_mm_max_epu8((__m128i)a, (__m128i)b));
}

static inline __attribute__((always_inline)) t_longs
	sum_halves(t_bytes bytes)
{
	return ((t_longs)_mm_sad_epu8((__m128i)bytes, _mm_setzero_si128()));
}

#endif
