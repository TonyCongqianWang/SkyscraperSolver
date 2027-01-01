/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   byte_vectors_any.h                                 :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2027/01/01 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2027/01/01 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef BYTE_VECTORS_ANY_H
# define BYTE_VECTORS_ANY_H
# include "byte_types.h"
# include "bit_ops.h"

# if !defined(__clang__) && __GNUC__ < 12
#  error "Targets other than x86-64 need GCC 12 or later, or clang."
# endif

/* The functions of byte_vectors.h for other little-endian targets. */

static inline __attribute__((always_inline)) t_bytes
	low_units(t_bytes a, t_bytes b, int unit)
{
	if (unit == BYTES)
		return (__builtin_shufflevector(a, b, 0, 16, 1, 17, 2, 18, 3, 19,
				4, 20, 5, 21, 6, 22, 7, 23));
	if (unit == SHORTS)
		return ((t_bytes)__builtin_shufflevector((t_shorts)a, (t_shorts)b,
				0, 8, 1, 9, 2, 10, 3, 11));
	if (unit == INTS)
		return ((t_bytes)__builtin_shufflevector((t_ints)a, (t_ints)b,
				0, 4, 1, 5));
	return ((t_bytes)__builtin_shufflevector((t_longs)a, (t_longs)b, 0, 2));
}

static inline __attribute__((always_inline)) t_bytes
	high_units(t_bytes a, t_bytes b, int unit)
{
	if (unit == BYTES)
		return (__builtin_shufflevector(a, b, 8, 24, 9, 25, 10, 26, 11, 27,
				12, 28, 13, 29, 14, 30, 15, 31));
	if (unit == SHORTS)
		return ((t_bytes)__builtin_shufflevector((t_shorts)a, (t_shorts)b,
				4, 12, 5, 13, 6, 14, 7, 15));
	if (unit == INTS)
		return ((t_bytes)__builtin_shufflevector((t_ints)a, (t_ints)b,
				2, 6, 3, 7));
	return ((t_bytes)__builtin_shufflevector((t_longs)a, (t_longs)b, 1, 3));
}

static inline __attribute__((always_inline)) t_bytes
	narrow(t_bytes a, t_bytes b, int unit)
{
	if (unit == INTS)
		return ((t_bytes)__builtin_shufflevector((t_shorts)a, (t_shorts)b,
				0, 2, 4, 6, 8, 10, 12, 14));
	return (__builtin_shufflevector(a, b, 0, 2, 4, 6, 8, 10, 12, 14,
			16, 18, 20, 22, 24, 26, 28, 30));
}

static inline __attribute__((always_inline)) t_bytes
	max_bytes(t_bytes a, t_bytes b)
{
	t_bytes	larger;

	larger = (t_bytes)(a > b);
	return ((a & larger) | (b & ~larger));
}

static inline __attribute__((always_inline)) t_longs
	sum_halves(t_bytes bytes)
{
	t_longs	sums;

	sums = ((t_longs)bytes & 0x00ff00ff00ff00ffULL)
		+ ((t_longs)bytes >> 8 & 0x00ff00ff00ff00ffULL);
	sums += sums >> 16;
	return ((sums + (sums >> 32)) & 0xffff);
}

#endif
