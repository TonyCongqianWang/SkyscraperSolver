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
#include <string.h>

/*
** The digits of a cell in the layer of its line: in the square or, at the last
** place, in the border. The ninth digit is left to set_row.
*/
static inline void
	add_cell(t_u64 *square, t_u64 *border, int place, t_spots digits)
{
	if (place < MAX_SIZE - 1)
		*square |= digits.square << place;
	else
		*border |= digits.border;
}

/* Each cell keeps what the clues of both of its lines and its given leave. */
static inline void
	set_row(const t_solver_state *puzzle, int size, int y,
						t_root_layers *root)
{
	t_spots	row;
	t_spots	spots;
	int		digits;
	int		x;

	row = (t_spots){0, 0};
	x = -1;
	while (++x < size)
	{
		digits = root->lines[size + y][x] & root->lines[x][y] & puzzle->tables
			.given_digits[(int)puzzle->run.given_grid[y * size + x]];
		spots = (t_spots){puzzle->tables.digit_columns[digits & 0xff],
			(t_u64)(digits & 0xff) << BORDER_SIDE};
		add_cell(&row.square, &row.border, x, spots);
		add_cell(&root->squares[COLUMN][x], &root->borders[COLUMN][x], y,
			spots);
		if (size < MAX_SIZE)
			continue ;
		row.border |= (t_u64)(digits >> 8) << x;
		root->borders[COLUMN][x] |= (t_u64)(digits >> 8) << y;
	}
	root->squares[ROW][y] = row.square;
	root->borders[ROW][y] = row.border;
}

/* The places of a digit in a row are the digit's row of the row's layer. */
static inline void
	set_places(int size, int y, t_root_layers *root)
{
	t_spots	row;
	t_u64	places;
	int		digit;

	row = (t_spots){root->squares[ROW][y], 0};
	if (size == MAX_SIZE)
		row.border = root->borders[ROW][y];
	digit = -1;
	while (++digit < size)
	{
		places = get_row(row, digit);
		if (y == MAX_SIZE - 1)
			root->borders[DIGIT][digit] |= places;
		else
		{
			root->squares[DIGIT][digit] |= (places & 0xff) << 8 * y;
			root->borders[DIGIT][digit] |= places >> 8 << (BORDER_SIDE + y);
		}
	}
}

/* With a constant size the loops are unrolled. */
static inline void
	set_layers(t_solver_state *puzzle, int size)
{
	t_root_layers	root;
	int				i;

	memset(root.squares, 0, sizeof(root.squares));
	memset(root.borders, 0, sizeof(root.borders));
	i = -1;
	while (++i < 2 * size)
		root.lines[i] = puzzle->tables.clue_digits[puzzle->run.clues[i][0]][
			puzzle->run.clues[i][1]];
	i = -1;
	while (++i < size)
		set_row(puzzle, size, i, &root);
	i = -1;
	while (++i < size)
		set_places(size, i, &root);
	memcpy(puzzle->run.cur_node->layers, root.squares, sizeof(root.squares));
	i = -1;
	while (++i < size)
		puzzle->run.cur_node->layers[BORDER][i]
			= root.borders[COLUMN][i] << BORDER_BITS * COLUMN
			| root.borders[ROW][i] << BORDER_BITS * ROW
			| root.borders[DIGIT][i] << BORDER_BITS * DIGIT;
	work_add(&puzzle->work, WORK_SETUP_CELL, size * size);
}

void	init_layers(t_solver_state *puzzle)
{
	if (puzzle->run.size == MAX_SIZE)
		set_layers(puzzle, MAX_SIZE);
	else if (puzzle->run.size == MAX_SIZE - 1)
		set_layers(puzzle, MAX_SIZE - 1);
	else if (puzzle->run.size == 7)
		set_layers(puzzle, 7);
	else if (puzzle->run.size == 6)
		set_layers(puzzle, 6);
	else if (puzzle->run.size == 5)
		set_layers(puzzle, 5);
	else
		set_layers(puzzle, puzzle->run.size);
}
