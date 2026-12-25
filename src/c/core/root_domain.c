/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   root_domain.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/14 18:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/14 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "root_domain.h"
#include "node_selection.h"
#include "layer_rows.h"
#include "bit_ops.h"
#include <string.h>

/* Column x of the layer gets the mask columns[x]. */
static void	set_layer(t_node_state *node, int view, int layer,
				const t_u16 *columns)
{
	t_u64	square;
	t_u64	border;
	int		x;

	square = 0;
	border = 0;
	x = -1;
	while (++x < MAX_SIZE - 1)
	{
		square |= spread_bits(columns[x] & 0xff) << x;
		border |= (t_u64)(columns[x] >> 8) << x;
	}
	border |= (t_u64)(columns[x] & 0xff) << BORDER_SIDE;
	border |= (t_u64)(columns[x] >> 8) << x;
	node->layers[view][layer] = square;
	node->layers[BORDER][layer] |= border << BORDER_BITS * view;
}

/* What the clues of both lines and the givens leave: cells[line][place]. */
static void	find_cell_digits(t_solver_state *puzzle,
				t_u16 cells[MAX_LINE_COUNT][MAX_SIZE])
{
	const t_u16	*clue_digits[MAX_LINE_COUNT];
	int			i;
	int			row;
	int			column;
	int			digits;

	i = -1;
	while (++i < 2 * puzzle->run.size)
		clue_digits[i] = puzzle->tables.clue_digits[puzzle->run.clues[i][0]][
			puzzle->run.clues[i][1]];
	i = -1;
	while (++i < puzzle->run.squared_size)
	{
		row = i / puzzle->run.size;
		column = i % puzzle->run.size;
		digits = clue_digits[column][row]
			& clue_digits[puzzle->run.size + row][column];
		if (puzzle->run.given_grid[i])
			digits &= 1 << (puzzle->run.given_grid[i] - 1);
		cells[column][row] = digits;
		cells[puzzle->run.size + row][column] = digits;
		work_add(&puzzle->work, WORK_SETUP_CELL, 1);
	}
}

/* A digit's places in the columns are the columns of its map. */
static void	set_layers(t_solver_state *puzzle)
{
	t_u16			cells[MAX_LINE_COUNT][MAX_SIZE];
	t_u16			places[MAX_SIZE];
	t_node_state	*node;
	int				i;
	int				column;

	memset(cells, 0, sizeof(cells));
	memset(places, 0, sizeof(places));
	find_cell_digits(puzzle, cells);
	node = puzzle->run.cur_node;
	i = -1;
	while (++i < puzzle->run.size)
	{
		set_layer(node, COLUMN, i, cells[i]);
		set_layer(node, ROW, i, cells[puzzle->run.size + i]);
	}
	while (--i >= 0)
	{
		column = -1;
		while (++column < puzzle->run.size)
			places[column] = get_row(get_candidates(node, COLUMN, column),
					i);
		set_layer(node, DIGIT, i, places);
	}
}

static void	init_lines(t_solver_state *puzzle)
{
	t_node_state	*node;
	int				line;

	node = puzzle->run.cur_node;
	line = -1;
	while (++line < 2 * puzzle->run.size)
	{
		node->open_cells[line] = puzzle->run.size;
		node->unfilled_lines |= 1ULL << line;
		node->open_clues |= (t_u64)(puzzle->run.clues[line][0] > 1) << line;
		node->open_clues |= (t_u64)(puzzle->run.clues[line][1] > 1)
			<< (line + CLUE_SHIFT);
	}
	init_line_scores(puzzle);
}

void	init_root_domain(t_solver_state *puzzle)
{
	int	i;

	puzzle->run.cur_node = &puzzle->run.nodes[0];
	memset(puzzle->run.cur_node, 0, sizeof(*puzzle->run.cur_node));
	i = -1;
	while (++i < WORD_COUNT)
		puzzle->run.cur_node->unplaced[i] = puzzle->tables.all_spots[i];
	init_lines(puzzle);
	set_layers(puzzle);
}
