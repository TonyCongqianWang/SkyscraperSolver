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

/* The digits with a state: gathers one bit of each non-zero byte. */
static inline int	state_digits(t_u64 states)
{
	states |= (states & 0x7f * STATE_ONES) + 0x7f * STATE_ONES;
	states = states >> 7 & STATE_ONES;
	return (states * 0x0102040810204080ULL >> 56);
}

/*
** A digit above the tallest so far is seen and becomes the tallest; one
** below it is hidden. k distinct buildings reach at least digit k - 1.
*/
void	sweep_out(t_line_side *side, const t_u64 *digit_states)
{
	t_u64	reach;
	t_u64	states;
	int		k;

	if (!side->end)
		return ;
	reach = digit_states[side->digits[0]] & STATE_ONES;
	side->reach[1] = reach;
	k = 1;
	while (k < side->end && reach)
	{
		states = digit_states[side->digits[k]];
		side->hidden[k] = spread_up(reach);
		reach = ((side->hidden[k] << 1 & 0xfe * STATE_ONES & states)
				| (reach & spread_up(states))) & ~0ULL << 8 * k;
		side->reach[++k] = reach;
	}
	side->end = k - !reach;
}

/* From the last cell to the first: the digits on a way to a needed state. */
void	sweep_back(t_line_side *side, const t_u64 *digit_states)
{
	t_u64	needed;
	t_u64	seen;
	t_u64	stay;
	int		k;

	needed = 0;
	k = side->end;
	while (k > 1)
	{
		needed |= side->needed[k--];
		seen = (needed & digit_states[side->digits[k]]) >> 1
			& 0x7f * STATE_ONES;
		stay = needed & side->reach[k]
			& spread_up(digit_states[side->digits[k]]);
		side->support[k] = side->digits[k]
			& state_digits((seen & side->hidden[k]) | spread_down(stay));
		needed = (spread_down(seen) & side->reach[k]) | stay;
	}
	if (k == 1)
		side->support[0] = state_digits(needed | side->needed[1]);
}
