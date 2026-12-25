/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_sweep.c                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "line_support.h"

#define LOW_BITS 0x7f7f7f7f7f7f7f7fULL

/* The states of each count above their lowest and below their highest digit. */
static inline t_u64	spread_up(t_u64 states)
{
	states <<= 8;
	states |= states << 8;
	states |= states << 16;
	return (states | states << 32);
}

static inline t_u64	spread_down(t_u64 states)
{
	states >>= 8;
	states |= states >> 8;
	states |= states >> 16;
	return (states | states >> 32);
}

/* Bit 0 of each byte that is not zero. */
static inline t_u64	used_bytes(t_u64 states)
{
	return ((states | ((states & LOW_BITS) + LOW_BITS)) >> 7 & STATE_ONES);
}

/*
** A digit above the tallest so far is seen and becomes the tallest; one
** below it is hidden. k distinct buildings reach at least digit k - 1.
** (cell << 8) - cell is every state of the cell's digits, cell | -cell every
** state from the lowest of them on.
*/
void	sweep_out(t_line_side *side)
{
	t_u64	reach;
	t_u64	cell;
	int		k;

	if (!side->end)
		return ;
	reach = side->digits >> side->first & STATE_ONES;
	side->reach[1] = reach;
	side->needed[1] = 0;
	k = 1;
	while (k < side->end && reach)
	{
		cell = side->digits >> (side->first + k * side->step) & STATE_ONES;
		side->hidden[k] = spread_up(reach);
		reach = ((side->hidden[k] << 1 & 0xfe * STATE_ONES
					& ((cell << 8) - cell))
				| (reach & (cell | -cell) << 8)) & ~0ULL << 8 * k;
		side->reach[++k] = reach;
		side->needed[k] = 0;
	}
	side->end = k - !reach;
}

/* From the last cell to the first: the digits on a way to a needed state. */
void	sweep_back(t_line_side *side)
{
	t_u64	needed;
	t_u64	cell;
	t_u64	seen;
	t_u64	stay;
	int		k;

	needed = 0;
	k = side->end;
	while (k > 1)
	{
		needed |= side->needed[k--];
		cell = side->digits >> (side->first + k * side->step) & STATE_ONES;
		seen = (needed & ((cell << 8) - cell)) >> 1 & LOW_BITS;
		stay = needed & side->reach[k] & (cell | -cell) << 8;
		side->support |= (cell & used_bytes((seen & side->hidden[k])
					| spread_down(stay))) << (side->first + k * side->step);
		needed = (spread_down(seen) & side->reach[k]) | stay;
	}
	if (k == 1)
		side->support |= used_bytes(needed | side->needed[1]) << side->first;
}
