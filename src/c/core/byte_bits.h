/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   byte_bits.h                                        :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2027/01/01 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2027/01/01 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef BYTE_BITS_H
# define BYTE_BITS_H
# include "byte_vectors.h"

/* Masks and counts in bytes, for targets without AVX2. */

/* The bits 0 to 15 of a mask as bytes, 255 for a bit that is set. */
static inline __attribute__((always_inline)) t_bytes
	spread_mask(t_u32 mask)
{
	t_bytes	bits;
	t_bytes	bytes;

	bits = (t_bytes)((t_longs){0} + 0x8040201008040201ULL);
	bytes = (t_bytes)(t_ints){mask};
	bytes = low_units(bytes, bytes, BYTES);
	bytes = low_units(bytes, bytes, SHORTS);
	bytes = low_units(bytes, bytes, INTS);
	return ((t_bytes)((bytes & bits) == bits));
}

/* Byte 8 of a vector, which is that of the last line, in all places. */
static inline __attribute__((always_inline)) t_bytes
	repeat_last(t_bytes bytes)
{
	bytes = high_units(bytes, bytes, BYTES);
	bytes = low_units(bytes, bytes, SHORTS);
	bytes = low_units(bytes, bytes, INTS);
	return (low_units(bytes, bytes, LONGS));
}

/* The number of bits in each byte. */
static inline __attribute__((always_inline)) t_bytes
	count_bits(t_bytes bytes)
{
	t_longs	sums;

	sums = (t_longs)bytes;
	sums -= sums >> 1 & 0x5555555555555555ULL;
	sums = (sums & 0x3333333333333333ULL)
		+ (sums >> 2 & 0x3333333333333333ULL);
	return ((t_bytes)((sums + (sums >> 4)) & 0x0f0f0f0f0f0f0f0fULL));
}

#endif
