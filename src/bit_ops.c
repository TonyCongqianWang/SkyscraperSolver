/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   bit_ops.c                                          :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/05 12:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/05 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "bit_ops.h"
#include "types.h"

/*
** Index of a single set bit via a de Bruijn multiply (bit 0..31). The
** product is truncated to 32 bits so the top five bits select the window.
*/
static int	single_bit_idx(t_u32 bit)
{
	static const char	g_debruijn[32] = {
		0, 1, 28, 2, 29, 14, 24, 3, 30, 22, 20, 15, 25, 17, 4, 8,
		31, 27, 13, 23, 21, 19, 16, 7, 26, 12, 18, 6, 11, 5, 10, 9
	};

	return (g_debruijn[(t_u32)(bit * 0x077CB531U) >> 27]);
}

int	lowest_bit_idx(int mask)
{
	unsigned int	m;

	m = (unsigned int)mask & 0xffffU;
	if (m == 0)
		return (-1);
	return (single_bit_idx(m & (0U - m)));
}

int	highest_bit_idx(int mask)
{
	unsigned int	m;

	m = (unsigned int)mask & 0xffffU;
	if (m == 0)
		return (-1);
	m |= m >> 1;
	m |= m >> 2;
	m |= m >> 4;
	m |= m >> 8;
	return (single_bit_idx(m ^ (m >> 1)));
}

int	bit_count(int mask)
{
	unsigned int	m;

	m = (unsigned int)mask & 0xffffU;
	m = m - ((m >> 1) & 0x5555U);
	m = (m & 0x3333U) + ((m >> 2) & 0x3333U);
	m = (m + (m >> 4)) & 0x0f0fU;
	return ((int)((m + (m >> 8)) & 0x1fU));
}
