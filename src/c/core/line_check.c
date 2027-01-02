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
#include "line_removal.h"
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

/*
** The highest digit on this side hides everything after it if fixed. It
** must be alone both in its digit row and in its cell. Folding the lower
** digit rows together also checks for empty cells after crossing lines
** have removed candidates in this pass. Its height must cover the whole
** side so the bound on the tallest of k distinct buildings still holds.
** The fixed building contributes one to every path through the prefix.
*/
static inline __attribute__((always_inline)) void
	trim_side(t_clue_side *side, int size, int is_last)
{
	t_u64	other;
	int		shift;
	int		top;
	int		cells;

	side->first = is_last * (size - 2);
	side->step = 1 - 2 * is_last;
	shift = 63 - __builtin_clzll(side->digits | 1);
	top = 1 << (shift & 7);
	other = side->digits ^ (1ULL << shift);
	if (shift < 8 * (side->cell_count - 1) || (other >> (shift & ~7)))
		return ;
	other |= other >> 32;
	other |= other >> 16;
	other |= other >> 8;
	cells = ((1 << side->cell_count) - 1)
		<< (is_last * (size - 1 - side->cell_count));
	if (((other & 0xff) ^ top) != (t_u64)cells)
		return ;
	side->cell_count = ((shift & 7) - side->first) * side->step;
	side->clue--;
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
	trim_side(side, puzzle->run.size, is_last);
	if (side->cell_count <= 1 || side->clue < 2)
	{
		puzzle->run.cur_node->open_clues &= ~bit;
		return (side->clue == side->cell_count + 1);
	}
	puzzle->run.clue_checks++;
	puzzle->run.cells_checked += side->cell_count;
	work_micro_begin(&puzzle->work, WORK_CONSTRAINT_CHECK_CALL);
	work_add(&puzzle->work, WORK_CONSTRAINT_CHECK_CALL, 1);
	work_add(&puzzle->work, WORK_CONSTRAINT_CHECK_CELL, side->cell_count);
	is_possible = check_clue(side);
	work_micro_end(&puzzle->work, WORK_CONSTRAINT_CHECK_CALL);
	if (side->is_settled)
		puzzle->run.cur_node->open_clues &= ~bit;
	return (is_possible);
}

int	check_line(t_solver_state *puzzle, int line, int *has_lost)
{
	t_clue_side	sides[2];
	t_u64		lost[PART_COUNT];

	work_add(&puzzle->work, WORK_LINE_INSPECTION, 1);
	split_line(puzzle, line, sides);
	if (!check_side(puzzle, line, 0, &sides[0])
		|| !check_side(puzzle, line, 1, &sides[1]))
	{
		count_failure(puzzle, line);
		return (0);
	}
	lost[0] = sides[0].lost | (sides[1].lost & LOW_BITS) << 1;
	lost[1] = gather_bits(sides[1].lost >> 7 & BYTE_ONES);
	if (!(lost[0] | lost[1]))
		return (1);
	*has_lost = 1;
	if (line < puzzle->run.size)
		remove_lost(puzzle, COLUMN, line, lost);
	else
		remove_lost(puzzle, ROW, line - puzzle->run.size, lost);
	return (1);
}
