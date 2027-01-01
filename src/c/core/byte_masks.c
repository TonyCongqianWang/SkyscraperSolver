/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   byte_masks.c                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "bit_ops.h"

/* Byte k first gets the whole mask, then keeps its bit k and moves it down. */
t_u64	spread_bits(t_u64 mask)
{
	return (((mask * BYTE_ONES & 0x8040201008040201ULL) + LOW_BITS) >> 7
		& BYTE_ONES);
}

t_u64	used_bytes(t_u64 bytes)
{
	return ((bytes | ((bytes & LOW_BITS) + LOW_BITS)) >> 7 & BYTE_ONES);
}

t_u32	gather_bits(t_u64 bytes)
{
	return (bytes * 0x0102040810204080ULL >> 56);
}

/* Added up in pairs of bits, then in fours, bytes and the whole word. */
int	long_bit_count(t_u64 mask)
{
	mask -= mask >> 1 & 0x5555555555555555ULL;
	mask = (mask & 0x3333333333333333ULL)
		+ (mask >> 2 & 0x3333333333333333ULL);
	return (((mask + (mask >> 4)) & 0x0f0f0f0f0f0f0f0fULL) * BYTE_ONES >> 56);
}
