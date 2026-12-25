/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   root_layers.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/14 18:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/14 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "root_domain.h"
#include "layer_rows.h"
#include "bit_ops.h"
#include <string.h>

/* The spots of a cell's digits in the layer of its line. */
static inline __attribute__((always_inline)) t_spots
	get_cell_spots(int place, t_u64 digits, int has_border)
{
	if (place == MAX_SIZE - 1)
		return ((t_spots){0, (digits & 0xff) << BORDER_SIDE
			| digits >> 8 << place});
	if (has_border)
		return ((t_spots){spread_bits(digits & 0xff) << place,
			digits >> 8 << place});
	return ((t_spots){spread_bits(digits) << place, 0});
}

/* Adds what the clues of both lines and the givens leave of a row's cells. */
static inline __attribute__((always_inline)) void
	add_row(t_solver_state *puzzle, t_u64 layers[WORD_COUNT][MAX_SIZE],
						int size, int row)
{
	const t_u16	*row_digits;
	int			column;
	int			digits;
	t_spots		spots;
	t_spots		line;

	line = (t_spots){0, 0};
	row_digits = puzzle->tables.clue_digits[puzzle->run.clues[size + row][0]][
		puzzle->run.clues[size + row][1]];
	column = -1;
	while (++column < size)
	{
		digits = row_digits[column] & puzzle->tables.clue_digits[
			puzzle->run.clues[column][0]][puzzle->run.clues[column][1]][row]
			& puzzle->tables.given_digits[
			(int)puzzle->run.given_grid[row * size + column]];
		spots = get_cell_spots(column, digits, size == MAX_SIZE);
		line.square |= spots.square;
		line.border |= spots.border;
		spots = get_cell_spots(row, digits, size == MAX_SIZE);
		layers[COLUMN][column] |= spots.square;
		layers[BORDER][column] |= spots.border << BORDER_BITS * COLUMN;
	}
	layers[ROW][row] = line.square;
	layers[BORDER][row] |= line.border << BORDER_BITS * ROW;
}

/* The places of a digit in a row are the digit's row of the row's layer. */
static inline __attribute__((always_inline)) void
	add_places(t_u64 layers[WORD_COUNT][MAX_SIZE], int size, int row)
{
	t_spots	line;
	t_u64	places;
	int		digit;

	line = (t_spots){layers[ROW][row], 0};
	if (size == MAX_SIZE)
		line.border = layers[BORDER][row] >> BORDER_BITS * ROW;
	digit = -1;
	while (++digit < size)
	{
		places = get_row(line, digit);
		if (row == MAX_SIZE - 1)
			layers[BORDER][digit] |= places << BORDER_BITS * DIGIT;
		else
		{
			layers[DIGIT][digit] |= (places & 0xff) << 8 * row;
			layers[BORDER][digit] |= places >> 8
				<< (BORDER_BITS * DIGIT + BORDER_SIDE + row);
		}
	}
}

/* With a constant size the loops are unrolled. */
static inline __attribute__((always_inline)) void
	set_layers(t_solver_state *puzzle, int size)
{
	t_u64	layers[WORD_COUNT][MAX_SIZE];
	int		row;

	memset(layers, 0, sizeof(layers));
	row = -1;
	while (++row < size)
		add_row(puzzle, layers, size, row);
	row = -1;
	while (++row < size)
		add_places(layers, size, row);
	memcpy(puzzle->run.cur_node->layers, layers, sizeof(layers));
	work_add(&puzzle->work, WORK_SETUP_CELL, size * size);
}

void	init_layers(t_solver_state *puzzle)
{
	if (puzzle->run.size == MAX_SIZE)
		set_layers(puzzle, MAX_SIZE);
	else if (puzzle->run.size == MAX_SIZE - 1)
		set_layers(puzzle, MAX_SIZE - 1);
	else
		set_layers(puzzle, puzzle->run.size);
}
