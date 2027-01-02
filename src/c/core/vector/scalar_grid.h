/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   scalar_grid.h                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SCALAR_GRID_H
# define SCALAR_GRID_H
# include "puzzle_structs.h"
# include "layer_rows.h"
# include "bit_ops.h"

/* The values of eight cells. The masks have their digits' bits at shift. */
static inline __attribute__((always_inline)) void
	join_eight(const t_u64 *masks, int shift, t_u8 *values)
{
	t_u64	bytes;
	int		i;

	bytes = BYTE_ONES;
	i = -1;
	while (++i < DIGIT_BITS)
		bytes += spread_bits(masks[i] >> shift & 0xff) << i;
	i = -1;
	while (++i < 8)
		values[i] = bytes >> 8 * i;
}

/* See vectors.h. Of the last row and column, the first eight cells come first. */
static inline __attribute__((always_inline)) void
	join_digits(const t_spots *cells, t_u8 *grid)
{
	t_u64	squares[DIGIT_BITS];
	t_u64	rows[DIGIT_BITS];
	t_u64	columns[DIGIT_BITS];
	int		i;

	i = -1;
	while (++i < DIGIT_BITS)
	{
		squares[i] = cells[i].square;
		rows[i] = get_row(cells[i], MAX_SIZE - 1);
		columns[i] = get_column(cells[i], MAX_SIZE - 1);
	}
	i = -1;
	while (++i < 8)
		join_eight(squares, 8 * i, grid + 8 * i);
	i = -1;
	while (++i < 2)
	{
		join_eight(rows, 8 * i, grid + LAST_ROW_BYTES + 8 * i);
		join_eight(columns, 8 * i, grid + LAST_COLUMN_BYTES + 8 * i);
	}
}

#endif
