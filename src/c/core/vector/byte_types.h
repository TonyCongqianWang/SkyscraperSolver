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

/* Four words, such as a t_layer. Not for arguments, as not every target can. */
typedef t_u64	t_words __attribute__((vector_size(32), may_alias));

/* The sizes of the units that low_units and high_units work on. */
# define BYTES 1
# define SHORTS 2
# define INTS 4
# define LONGS 8

#endif
