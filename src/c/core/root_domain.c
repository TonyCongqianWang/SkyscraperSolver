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
#include "candidates.h"
#include "node_selection.h"
#include "bit_ops.h"
#include <string.h>

#define BYTE_ONES 0x0101010101010101ULL
/* Bit k of byte k. */
#define DIAGONAL 0x8040201008040201ULL
#define LOW_BITS 0x7f7f7f7f7f7f7f7fULL

/* A cell keeps what the clues of both lines and its given leave. */
static void	set_root_cells(t_solver_state *puzzle)
{
	const t_u16		*clue_digits[MAX_LINE_COUNT];
	const t_cell	*at;
	int				digits;
	int				i;

	i = -1;
	while (++i < 2 * puzzle->run.size)
		clue_digits[i] = puzzle->tables.clue_digits[puzzle->run.clues[i][0]][
			puzzle->run.clues[i][1]];
	i = -1;
	while (++i < puzzle->run.squared_size)
	{
		at = &puzzle->tables.cells[i];
		digits = clue_digits[at->lines[0]][at->places[0]]
			& clue_digits[at->lines[1]][at->places[1]];
		if (puzzle->run.given_grid[i])
			digits &= 1 << (puzzle->run.given_grid[i] - 1);
		puzzle->run.cur_node->cells[i] = digits;
		if (!digits)
			puzzle->run.is_invalid = 1;
		else if (!(digits & (digits - 1)))
			queue_single(puzzle, i, lowest_bit(digits));
		work_add(&puzzle->work, WORK_SETUP_CELL, 1);
	}
}

/* Bit 0 of byte k for bit k of an eight bit mask. */
static inline t_u64	spread_bits(t_u64 mask)
{
	return (((mask * BYTE_ONES & DIAGONAL) + LOW_BITS) >> 7 & BYTE_ONES);
}

/*
** Turns the digits of the line's cells into the places of its digits. The
** first eight of each fill a word, byte d for digit d: a cell's digits are
** spread over the bytes and shifted to its place.
*/
static void	set_line_places(t_solver_state *puzzle, int line)
{
	t_u16	*places;
	t_u64	first_eight;
	int		digits;
	int		i;

	places = puzzle->run.cur_node->places[line];
	first_eight = 0;
	digits = 0;
	i = -1;
	while (++i < puzzle->run.size)
	{
		digits = puzzle->run.cur_node->cells[
			puzzle->tables.line_cells[line][i]];
		places[8] |= (digits >> 8) << i;
		if (i < 8)
			first_eight |= spread_bits(digits & 0xff) << i;
	}
	i = -1;
	while (++i < 8)
		places[i] = (first_eight >> 8 * i & 0xff)
			| (digits >> i & (puzzle->run.size > 8)) << 8;
}

static void	queue_line_singles(t_solver_state *puzzle, int line)
{
	int	digit;
	int	places;

	digit = -1;
	while (++digit < puzzle->run.size)
	{
		places = puzzle->run.cur_node->places[line][digit];
		if (!places)
			puzzle->run.is_invalid = 1;
		else if (!(places & (places - 1)))
			queue_single(puzzle, puzzle->tables.line_cells[line][
				lowest_bit(places)], digit);
	}
	if (puzzle->run.clues[line][0] || puzzle->run.clues[line][1])
		puzzle->run.cur_node->open_lines |= 1u << line;
}

void	init_root_domain(t_solver_state *puzzle)
{
	int	i;

	puzzle->run.cur_node = &puzzle->run.nodes[0];
	memset(puzzle->run.cur_node, 0, sizeof(*puzzle->run.cur_node));
	puzzle->run.cur_node->unfilled_lines = (1u << 2 * puzzle->run.size) - 1;
	memset(puzzle->run.cur_node->open_cells, puzzle->run.size,
		2 * puzzle->run.size);
	init_line_scores(puzzle);
	set_root_cells(puzzle);
	i = -1;
	while (++i < 2 * puzzle->run.size)
	{
		set_line_places(puzzle, i);
		queue_line_singles(puzzle, i);
	}
	puzzle->run.cur_node->dirty_lines = puzzle->run.cur_node->open_lines;
}
