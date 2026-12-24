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
#include "candidates.h"
#include "bit_ops.h"
#include <string.h>

/* The cell's digits fill a column of its line's layer. */
static inline __attribute__((always_inline)) void
	set_digits(t_part *parts, t_candidate cell, int view,
						t_u64 digits)
{
	t_u64	*first;
	t_u64	*second;
	int		place;

	first = &parts[0].layers[view][cell.at[view]];
	second = &parts[1].layers[view][cell.at[view]];
	place = cell.at[!view];
	if (place < 8)
		*first |= spread_bits(digits & 0xff) << place;
	else
		*second |= (digits & 0xff) << SIDE_SHIFT;
	*second |= (digits >> 8) << place;
}

/* A cell keeps what the clues of both lines and its given leave. */
static void	set_root_cells(t_solver_state *puzzle, t_part *parts)
{
	const t_u16	*clue_digits[MAX_LINE_COUNT];
	t_candidate	cell;
	int			digits;
	int			i;

	i = -1;
	while (++i < 2 * puzzle->run.size)
		clue_digits[i] = puzzle->tables.clue_digits[puzzle->run.clues[i][0]][
			puzzle->run.clues[i][1]];
	i = -1;
	while (++i < puzzle->run.squared_size)
	{
		cell.at[COLUMN] = i % puzzle->run.size;
		cell.at[ROW] = i / puzzle->run.size;
		digits = clue_digits[cell.at[COLUMN]][cell.at[ROW]]
			& clue_digits[puzzle->run.size + cell.at[ROW]][cell.at[COLUMN]];
		if (puzzle->run.given_grid[i])
			digits &= 1 << (puzzle->run.given_grid[i] - 1);
		set_digits(parts, cell, COLUMN, digits);
		set_digits(parts, cell, ROW, digits);
		work_add(&puzzle->work, WORK_SETUP_CELL, 1);
	}
}

/* A digit's places in the rows are the rows of its map. */
static void	set_digit_map(t_solver_state *puzzle, t_part *parts, int digit)
{
	t_u64	places;
	int		row;

	row = -1;
	while (++row < puzzle->run.size)
	{
		places = get_layer_row(puzzle->run.cur_node, ROW, row, digit);
		if (row < 8)
		{
			parts[0].layers[DIGIT][digit] |= (places & 0xff) << 8 * row;
			parts[1].layers[DIGIT][digit] |= (places >> 8)
				<< (SIDE_SHIFT + row);
		}
		else
			parts[1].layers[DIGIT][digit] |= places;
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
	t_part	*parts;
	int		i;

	puzzle->run.cur_node = &puzzle->run.nodes[0];
	memset(puzzle->run.cur_node, 0, sizeof(*puzzle->run.cur_node));
	init_lines(puzzle);
	parts = puzzle->run.cur_node->parts;
	set_root_cells(puzzle, parts);
	i = -1;
	while (++i < puzzle->run.size)
		set_digit_map(puzzle, parts, i);
	i = -1;
	while (++i < VIEW_COUNT)
	{
		parts[0].unplaced[i] = puzzle->tables.squares[0];
		parts[1].unplaced[i] = puzzle->tables.squares[1];
	}
}
