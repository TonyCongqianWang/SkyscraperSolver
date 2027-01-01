/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   byte_types.h                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2027/01/01 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2027/01/01 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef BYTE_TYPES_H
# define BYTE_TYPES_H
# include "types.h"

/*
** Sixteen bytes that are worked on at once, also seen as wider numbers. GCC and
** Clang translate the operators of these types for every target.
*/
typedef t_u8	t_bytes __attribute__((vector_size(16), may_alias));
typedef t_u16	t_shorts __attribute__((vector_size(16), may_alias));
typedef t_u32	t_ints __attribute__((vector_size(16), may_alias));
typedef t_u64	t_longs __attribute__((vector_size(16), may_alias));
typedef int32_t	t_signed __attribute__((vector_size(16), may_alias));
typedef float	t_floats __attribute__((vector_size(16), may_alias));

/* Four words, such as a t_layer. Not for arguments, as not every target can. */
typedef t_u64	t_words __attribute__((vector_size(32), may_alias));

/* The sizes of the units that low_units, high_units and narrow work on. */
# define BYTES 1
# define SHORTS 2
# define INTS 4
# define LONGS 8

/*
** 4 * log2(n | 1) of each number, rounded down, with straight lines between the
** powers of 2. The bits of a float from 21 on are the exponent, which has 127
** added, and the first two of the mantissa.
*/
static inline __attribute__((always_inline)) t_ints
	scale_log(t_ints numbers)
{
	t_floats	floats;

	floats = __builtin_convertvector((t_signed)(numbers | 1), t_floats);
	return (((t_ints)floats >> 21) - 4 * 127);
}

#endif
