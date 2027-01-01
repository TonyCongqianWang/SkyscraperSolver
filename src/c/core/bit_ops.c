/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   bit_ops.c                                          :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "bit_ops.h"

int	lowest_bit(t_u32 mask)
{
	return (__builtin_ctz(mask));
}

int	lowest_long_bit(t_u64 mask)
{
	return (__builtin_ctzll(mask));
}

int	highest_bit(t_u64 mask)
{
	return (63 - __builtin_clzll(mask));
}

int	bit_count(t_u32 mask)
{
	return ((spread_bits(mask & 0xff) * BYTE_ONES >> 56) + (mask >> 8));
}
