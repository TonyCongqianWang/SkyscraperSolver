/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   grid_bytes.h                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2027/01/01 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2027/01/01 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef GRID_BYTES_H
# define GRID_BYTES_H
# include "bit_ops.h"
# include "grid_tables.h"
# ifdef __AVX2__
#  include "grid_spread_avx2.h"
#  include "grid_sums_avx2.h"
# else
#  include "grid_spread.h"
#  include "grid_sums.h"
# endif

/*
** One byte for each cell of the grid, in GRID_PARTS vectors that are laid out
** like t_grid_bytes (puzzle_structs.h). Lines have one byte each, from byte 0
** on. The functions, with the same results for both widths:
**
**   spread_rows: to each cell the byte of its row;
**   spread_marks: 255 for the cells whose bit is set, 0 for the others; those
**     of the last row and column are given as bytes;
**   spread_scores: for each cell the score of its row, that of its column and
**     its steps along both (take_steps);
**   count_columns: how many cells of each column are marked;
**   scale_sums: scale_log of the sum of each column and of each row;
**   find_largest: the index of the largest byte, the first if several are.
*/

/* The digit in the cell that has this index in t_grid_bytes. */
static inline __attribute__((always_inline)) t_candidate
	get_grid_candidate(int digit, int index)
{
	t_candidate	candidate;

	candidate.at[COLUMN] = g_cells[2 * index];
	candidate.at[ROW] = g_cells[2 * index + 1];
	candidate.at[DIGIT] = digit;
	return (candidate);
}

/*
** The same for the rows: the bits of the first eight cells of each, and the
** marks of the last ones.
*/
static inline __attribute__((always_inline)) t_bytes
	count_rows(t_bytes rows, t_bytes last_column)
{
	return (count_bits(rows) - last_column);
}

#endif
