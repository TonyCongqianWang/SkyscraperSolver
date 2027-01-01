/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   clue_states.h                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2027/01/01 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2027/01/01 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef CLUE_STATES_H
# define CLUE_STATES_H
# include "bit_ops.h"

/* Steps of the sweeps in clue_check.h. */

/* The states of each count above their lowest and below their highest digit. */
static inline __attribute__((always_inline)) t_u64
	spread_up(t_u64 states)
{
	states <<= 8;
	states |= states << 8;
	states |= states << 16;
	return (states | states << 32);
}

static inline __attribute__((always_inline)) t_u64
	spread_down(t_u64 states)
{
	states >>= 8;
	states |= states >> 8;
	states |= states >> 16;
	return (states | states >> 32);
}

/*
** The digits of a side, moved so that the cell a sweep is at has bit 0 of each
** byte, or bit 7 if the cells go down: that cell, its digits at that place, and
** all moved on by a cell. The steps are constant where these are inlined.
*/
static inline __attribute__((always_inline)) t_u64
	get_cell(t_u64 digits, int step)
{
	return (digits >> 7 * (step < 0) & BYTE_ONES);
}

static inline __attribute__((always_inline)) t_u64
	put_cell(t_u64 cell, int step)
{
	return (cell << 7 * (step < 0));
}

static inline __attribute__((always_inline)) t_u64
	pass_cell(t_u64 digits, int step)
{
	if (step > 0)
		return (digits >> 1);
	return (digits << 1);
}

#endif
