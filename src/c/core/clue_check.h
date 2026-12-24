/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   clue_check.h                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef CLUE_CHECK_H
# define CLUE_CHECK_H
# include "puzzle_structs.h"
# include "bit_ops.h"

/*
** Defined here as it is worth an own copy for each direction.
**
** What a clue leaves the cells between it and the tallest building of its
** line, its side; everything behind that building is hidden. The cells are
** passed one by one from the clue on, and what was passed is reduced to its
** tallest building and the number of buildings seen. That forgets which
** buildings were used, so one may count twice: the result can keep digits no
** permutation has, and it never drops one that some permutation has. A side
** with a single candidate per cell is checked exactly.
**
** A set of such states is one word: byte m, bit c - 1 stands for "digit m is
** the tallest and c buildings are seen". The tallest digit of the line is not
** in there, so 8 bytes and 8 bits suffice for size 9.
*/

/*
** digits holds the candidates of the side, one byte per digit; cell k from the
** clue on has bit first + k * step in each. lost has the same form: those that
** the clue rules out. The clue is at least 2, and there are cells. is_settled:
** the clue can no longer rule out anything, however the side is filled.
*/
typedef struct s_clue_side
{
	t_u64	digits;
	t_u64	lost;
	int		first;
	int		step;
	int		cell_count;
	int		clue;
	int		is_settled;
}	t_clue_side;

/*
** The way from the clue: the states in front of cell k, and the counts of those
** with a lower tallest building, spread to all digits above it. The arrays are
** in a struct as compilers unroll the loops only if they see the bounds.
*/
typedef struct s_walk
{
	t_u64	reach[MAX_SIZE];
	t_u64	hidden[MAX_SIZE];
}	t_walk;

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
** Fills reach[k], the states after k cells, and hidden[k], those that a taller
** building in the next cell can follow. A digit above the tallest so far is
** seen and becomes the tallest; one below it is hidden. k distinct buildings
** reach at least digit k - 1. (cell << 8) - cell is every state of the cell's
** digits, cell | -cell every state from the lowest of them on.
*/
static inline __attribute__((always_inline)) t_u64
	sweep_out(const t_clue_side *side, t_walk *walk)
{
	t_u64	states;
	t_u64	cell;
	t_u64	seen;
	int		k;

	states = side->digits >> side->first & BYTE_ONES;
	walk->reach[1] = states;
	k = 1;
	while (k < side->cell_count)
	{
		cell = side->digits >> (side->first + k * side->step) & BYTE_ONES;
		walk->hidden[k] = spread_up(states);
		seen = walk->hidden[k] << 1 & 0xfe * BYTE_ONES & ((cell << 8) - cell);
		states = (seen | (states & (cell | -cell) << 8)) & ~0ULL << 8 * k;
		walk->reach[++k] = states;
	}
	return (states);
}

/*
** From the last cell to the first: the digits on no way to a needed state. Seen
** ones come from a lower state, hidden ones are lower than a state that stays.
** Both are spread down at once, the latter as bit 7: it is free, as no 8
** buildings are seen before the last of 8 cells. Adding LOW_BITS sets it in
** the bytes with a state.
*/
static inline __attribute__((always_inline)) t_u64
	sweep_back(const t_clue_side *side, const t_walk *walk,
						t_u64 needed)
{
	t_u64	lost;
	t_u64	cell;
	t_u64	seen;
	t_u64	lower;
	int		k;

	lost = 0;
	k = side->cell_count;
	while (--k > 0)
	{
		cell = side->digits >> (side->first + k * side->step) & BYTE_ONES;
		seen = (needed & ((cell << 8) - cell)) >> 1 & LOW_BITS;
		needed &= walk->reach[k] & (cell | -cell) << 8;
		lower = spread_down(seen | ((needed + LOW_BITS) & ~LOW_BITS));
		lost |= (cell & ~((lower | ((seen & walk->hidden[k]) + LOW_BITS)) >> 7))
			<< (side->first + k * side->step);
		needed |= lower & walk->reach[k];
	}
	cell = side->digits >> side->first & BYTE_ONES;
	return (lost | (cell & ~used_bytes(needed)) << side->first);
}

/* Sets lost and is_settled; 0 when the side cannot be filled. */
static inline __attribute__((always_inline)) int
	check_clue(t_clue_side *side)
{
	t_walk	walk;
	t_u64	states;
	t_u64	needed;

	states = sweep_out(side, &walk);
	needed = states & BYTE_ONES << (side->clue - 2);
	side->is_settled = needed == states;
	side->lost = 0;
	if (needed && !side->is_settled)
		side->lost = sweep_back(side, &walk, needed);
	return (needed != 0);
}

#endif
