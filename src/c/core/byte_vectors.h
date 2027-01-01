/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   byte_vectors.h                                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2027/01/01 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2027/01/01 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef BYTE_VECTORS_H
# define BYTE_VECTORS_H
# ifdef __SSE2__
#  include "byte_vectors_sse2.h"
# else
#  include "byte_vectors_any.h"
# endif

/*
** What the operators cannot express, or only slowly, each target does in its
** own way, with the same results:
**
**   low_units, high_units: the first or the last units of both vectors, by
**     turns. The unit has BYTES, SHORTS, INTS or LONGS;
**   narrow: the INTS or SHORTS of both vectors with half the width;
**   max_bytes: the larger of each two bytes;
**   sum_halves: the sums of the bytes of each half, as LONGS.
*/

/* A bit for each byte, which is 0 or 255. */
# ifdef __SSE2__

static inline __attribute__((always_inline)) t_u32
	get_marks(t_bytes marks)
{
	return ((t_u32)_mm_movemask_epi8((__m128i)marks));
}
# else

static inline __attribute__((always_inline)) t_u32
	get_marks(t_bytes marks)
{
	t_longs	bits;

	bits = (t_longs)marks & BYTE_ONES;
	return (gather_bits(bits[0]) | gather_bits(bits[1]) << 8);
}
# endif

#endif
