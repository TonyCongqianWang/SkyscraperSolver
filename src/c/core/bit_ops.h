/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   bit_ops.h                                          :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef BIT_OPS_H
# define BIT_OPS_H
# include "types.h"

/* Bit 0, and all bits but the last, of each byte of a word. */
# define BYTE_ONES 0x0101010101010101ULL
# define LOW_BITS 0x7f7f7f7f7f7f7f7fULL

/* Index of the lowest and the highest set bit of a non-zero mask. */
int		lowest_bit(t_u32 mask);
int		lowest_long_bit(t_u64 mask);
int		highest_bit(t_u32 mask);
/* Of a mask of up to nine bits; the builtin is a slow call on plain x86-64. */
int		bit_count(t_u32 mask);
/* Of any mask. */
int		long_bit_count(t_u64 mask);
/* A mask of eight bits as bit 0 of each byte, and back. */
t_u64	spread_bits(t_u64 mask);
t_u32	gather_bits(t_u64 bytes);
/* Bit 0 of each byte that is not zero. */
t_u64	used_bytes(t_u64 bytes);

#endif
