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
#include "bit_ops.h"
#include <string.h>

static inline void	set_root_cell(t_solver_state *puzzle, int cell, int digits)
{
	const t_cell	*at;
	t_node_state	*node;
	int				digit;

	node = puzzle->run.cur_node;
	at = &puzzle->tables.cells[cell];
	node->cells[cell] = digits;
	if (!digits)
		puzzle->run.is_invalid = 1;
	else if (!(digits & (digits - 1)))
		queue_single(puzzle, cell, lowest_bit(digits));
	while (digits)
	{
		digit = lowest_bit(digits);
		digits &= digits - 1;
		node->places[at->lines[0]][digit] |= 1 << at->places[0];
		node->places[at->lines[1]][digit] |= 1 << at->places[1];
	}
	work_add(&puzzle->work, WORK_SETUP_CELL, 1);
}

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
		set_root_cell(puzzle, i, digits);
	}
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
	puzzle->run.cur_node->num_unset = puzzle->run.squared_size;
	memset(puzzle->run.cur_node->open_cells, puzzle->run.size,
		2 * puzzle->run.size);
	set_root_cells(puzzle);
	i = -1;
	while (++i < 2 * puzzle->run.size)
		queue_line_singles(puzzle, i);
	puzzle->run.cur_node->dirty_lines = puzzle->run.cur_node->open_lines;
}
