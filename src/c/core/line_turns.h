/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_turns.h                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2027/01/01 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2027/01/01 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef LINE_TURNS_H
# define LINE_TURNS_H
# include "puzzle_structs.h"
# include "byte_vectors.h"

/*
** Places by lines instead of lines by places, for eight lines: turned[i] has
** the places 2 * i and 2 * i + 1 of all lines, one after the other. The loops
** here and in cell_priors.c are short enough for the compilers to unroll them.
*/
static inline __attribute__((always_inline)) void
	turn_lines(const t_bytes *lines, t_bytes *turned)
{
	t_bytes	low[4];
	t_bytes	pairs[4];
	int		i;

	i = -1;
	while (++i < 4)
		low[i] = low_units(lines[i], lines[i + 4], BYTES);
	pairs[0] = low_units(low[0], low[2], BYTES);
	pairs[1] = high_units(low[0], low[2], BYTES);
	pairs[2] = low_units(low[1], low[3], BYTES);
	pairs[3] = high_units(low[1], low[3], BYTES);
	turned[0] = low_units(pairs[0], pairs[2], BYTES);
	turned[1] = high_units(pairs[0], pairs[2], BYTES);
	turned[2] = low_units(pairs[1], pairs[3], BYTES);
	turned[3] = high_units(pairs[1], pairs[3], BYTES);
}

/* The ninth place of nine lines, in their order. */
static inline __attribute__((always_inline)) t_bytes
	turn_last(const t_bytes *lines)
{
	t_bytes	high[4];
	int		i;

	i = -1;
	while (++i < 4)
		high[i] = high_units(lines[i], lines[i + 4], BYTES);
	high[0] = low_units(high[0], high[2], BYTES);
	high[1] = low_units(high[1], high[3], BYTES);
	return (low_units(low_units(high[0], high[1], BYTES),
			high_units(lines[8], lines[8], LONGS), LONGS));
}

#endif
