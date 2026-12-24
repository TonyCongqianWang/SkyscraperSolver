/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   singles.c                                          :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "candidates.h"
#include "bit_ops.h"

/* The digit has its place in the cell's column (side 0) or row (side 1). */
static inline void	clear_line(t_solver_state *puzzle, const t_cell *at,
						int side, int digit)
{
	t_u16	*places;
	int		others;
	int		place;
	int		crossing;

	places = &puzzle->run.cur_node->places[at->lines[side]][digit];
	others = *places & ~(1 << at->places[side]);
	*places = 1 << at->places[side];
	crossing = (1 - side) * puzzle->run.size;
	while (others)
	{
		place = lowest_bit(others);
		others &= others - 1;
		shrink_cell(puzzle,
			puzzle->tables.line_cells[at->lines[side]][place], 1 << digit);
		shrink_places(puzzle, crossing + place, digit,
			1 << at->places[1 - side]);
		work_add(&puzzle->work, WORK_DOMAIN_INVALIDATION, 1);
	}
}

/* The other digits leave the cell, which need not be queued again. */
static inline void	clear_cell(t_solver_state *puzzle, t_choice single,
						const t_cell *at)
{
	t_u16	*digits;
	int		others;
	int		digit;

	digits = &puzzle->run.cur_node->cells[single.cell];
	others = *digits & ~(1 << single.digit);
	*digits = PLACED | 1 << single.digit;
	while (others)
	{
		digit = lowest_bit(others);
		others &= others - 1;
		shrink_places(puzzle, at->lines[0], digit, 1 << at->places[0]);
		shrink_places(puzzle, at->lines[1], digit, 1 << at->places[1]);
		work_add(&puzzle->work, WORK_DOMAIN_INVALIDATION, 1);
	}
}

static inline void	fill_cell(t_node_state *node, int line)
{
	node->open_cells[line]--;
	node->unfilled_lines &= ~((t_u32)(!node->open_cells[line]) << line);
}

static inline void	place_single(t_solver_state *puzzle, t_choice single)
{
	t_node_state	*node;
	const t_cell	*at;

	node = puzzle->run.cur_node;
	at = &puzzle->tables.cells[single.cell];
	fill_cell(node, at->lines[0]);
	fill_cell(node, at->lines[1]);
	node->dirty_lines |= at->line_bits;
	clear_cell(puzzle, single, at);
	clear_line(puzzle, at, 0, single.digit);
	clear_line(puzzle, at, 1, single.digit);
	work_add(&puzzle->work, WORK_ASSIGNMENT, 1);
}

int	place_singles(t_solver_state *puzzle)
{
	const t_node_state	*node;
	t_choice			single;

	node = puzzle->run.cur_node;
	while (puzzle->run.single_count && !puzzle->run.is_invalid)
	{
		single = puzzle->run.singles[--puzzle->run.single_count];
		if (!(node->cells[single.cell] >> single.digit & 1))
			puzzle->run.is_invalid = 1;
		else if (!(node->cells[single.cell] & PLACED))
			place_single(puzzle, single);
	}
	return (!puzzle->run.is_invalid);
}
