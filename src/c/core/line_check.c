/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_check.c                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "line_check.h"
#include "clue_check.h"
#include "node_selection.h"
#include "layer_rows.h"
#include "placement.h"
#include "bit_ops.h"

/*
** The tallest building splits the line. The side of the first clue holds the
** places before it. That of the last clue is stored one bit lower, so that its
** cells fit a byte, too.
*/
static inline __attribute__((always_inline)) void
	split_line(const t_solver_state *puzzle, int line,
						t_clue_side *sides)
{
	t_spots	spots;
	t_u64	before;
	int		view;
	int		tallest;

	view = line >= puzzle->run.size;
	spots = get_line(puzzle->run.cur_node, view, line - view * puzzle->run.size,
			puzzle->run.size == MAX_SIZE);
	sides[1].digits = spots.square >> 1 & LOW_BITS;
	if (puzzle->run.size == MAX_SIZE)
	{
		tallest = lowest_bit(spots.border);
		sides[1].digits |= spread_bits(spots.border >> BORDER_SIDE & 0xff) << 7;
	}
	else
	{
		tallest = lowest_long_bit(spots.square >> 8 * (puzzle->run.size - 1));
		spots.square &= ~(~0ULL << 8 * (puzzle->run.size - 1));
		sides[1].digits &= spots.square >> 1;
	}
	before = ((1ULL << tallest) - 1) * BYTE_ONES;
	sides[0].digits = spots.square & before;
	sides[0].cell_count = tallest;
	sides[1].digits &= ~before;
	sides[1].cell_count = puzzle->run.size - 1 - tallest;
}

/*
** A clue that is settled is not checked again in this subtree. A side with one
** cell always meets its clue, which is 2 as the empty line allows no other.
** While only the tallest building is placed, a clue from wait_clue on rarely
** rules out more than on the empty line, so it waits for the next building.
*/
static inline __attribute__((always_inline)) int
	is_check_due(t_solver_state *puzzle, int line,
						t_u64 bit, const t_clue_side *side)
{
	if (!(puzzle->run.cur_node->open_clues & bit))
		return (0);
	if (side->cell_count == 1)
	{
		puzzle->run.cur_node->open_clues &= ~bit;
		return (0);
	}
	return ((side->clue < puzzle->tables.wait_clue)
		| (puzzle->run.cur_node->open_cells[line] != puzzle->run.size - 1));
}

/* Without a check nothing is lost. */
static inline __attribute__((always_inline)) int
	check_side(t_solver_state *puzzle, int line, int is_last,
						t_clue_side *side)
{
	t_u64	bit;
	int		is_possible;

	bit = 1ULL << (line + is_last * CLUE_SHIFT);
	side->lost = 0;
	side->clue = puzzle->run.clues[line][is_last];
	if (!is_check_due(puzzle, line, bit, side))
		return (1);
	side->first = is_last * (puzzle->run.size - 2);
	side->step = 1 - 2 * is_last;
	puzzle->run.clue_checks++;
	puzzle->run.cells_checked += side->cell_count;
	work_add(&puzzle->work, WORK_CONSTRAINT_CHECK_CALL, 1);
	work_add(&puzzle->work, WORK_CONSTRAINT_CHECK_CELL, side->cell_count);
	work_micro_begin(&puzzle->work, WORK_CONSTRAINT_CHECK_CALL);
	is_possible = check_clue(side);
	work_micro_end(&puzzle->work, WORK_CONSTRAINT_CHECK_CALL);
	if (side->is_settled)
		puzzle->run.cur_node->open_clues &= ~bit;
	return (is_possible);
}

/*
** Removes lost[0] of the square and lost[1] of the border. The line's own layer
** loses all at once.
*/
static inline __attribute__((always_inline)) void
	remove_lost(t_solver_state *puzzle, int line, const t_u64 *lost)
{
	t_u64	bits;
	int		view;
	int		layer;
	int		part;

	view = line >= puzzle->run.size;
	layer = line - view * puzzle->run.size;
	puzzle->run.cur_node->layers[view][layer] &= ~lost[0];
	puzzle->run.cur_node->layers[BORDER][layer]
		&= ~(lost[1] << BORDER_BITS * view);
	part = -1;
	while (++part < PART_COUNT)
	{
		bits = lost[part];
		while (bits)
		{
			remove_candidate(puzzle, get_candidate(view, layer, part,
					lowest_long_bit(bits)), view);
			bits &= bits - 1;
		}
	}
}

int	check_line(t_solver_state *puzzle, int line, int *has_lost)
{
	t_clue_side	sides[2];
	t_u64		lost[PART_COUNT];

	split_line(puzzle, line, sides);
	if (!check_side(puzzle, line, 0, &sides[0])
		|| !check_side(puzzle, line, 1, &sides[1]))
	{
		count_failure(puzzle, line);
		return (0);
	}
	lost[0] = sides[0].lost | (sides[1].lost & LOW_BITS) << 1;
	lost[1] = (t_u64)gather_bits(sides[1].lost >> 7 & BYTE_ONES) << BORDER_SIDE;
	if (!(lost[0] | lost[1]))
		return (1);
	*has_lost = 1;
	remove_lost(puzzle, line, lost);
	return (1);
}
