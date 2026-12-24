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
#include "candidates.h"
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
	const t_part	*parts;
	t_u64			rows;
	t_u64			before;
	int				view;
	int				tallest;

	parts = puzzle->run.cur_node->parts;
	view = line >= puzzle->run.size;
	rows = parts[0].layers[view][line - view * puzzle->run.size];
	tallest = lowest_bit(get_layer_row(puzzle->run.cur_node, view,
				line - view * puzzle->run.size, puzzle->run.size - 1));
	if (puzzle->run.size < MAX_SIZE)
		rows &= ~(~0ULL << 8 * (puzzle->run.size - 1));
	before = ((1ULL << tallest) - 1) * BYTE_ONES;
	sides[0].digits = rows & before;
	sides[0].cell_count = tallest;
	sides[1].digits = rows >> 1 & LOW_BITS;
	if (puzzle->run.size == MAX_SIZE)
		sides[1].digits |= spread_bits(parts[1].layers[view][
				line - view * MAX_SIZE] >> SIDE_SHIFT) << 7;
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
** The line's own layer loses all at once. Always inlined for a fixed view: with
** a variable one the candidates would pass through memory.
*/
static inline __attribute__((always_inline)) void
	remove_lost(t_solver_state *puzzle, int view, int layer,
						const t_u64 *lost)
{
	t_scan	scan;
	t_u64	spots;

	scan.view = view;
	scan.part = -1;
	while (++scan.part < PART_COUNT)
	{
		spots = lost[scan.part];
		puzzle->run.cur_node->parts[scan.part].layers[view][layer] &= ~spots;
		while (spots)
		{
			remove_candidate(puzzle, get_candidate(&scan, layer,
					lowest_long_bit(spots)), view);
			spots &= spots - 1;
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
	if (!(sides[0].lost | sides[1].lost))
		return (1);
	*has_lost = 1;
	lost[0] = sides[0].lost | (sides[1].lost & LOW_BITS) << 1;
	lost[1] = (t_u64)gather_bits(sides[1].lost >> 7 & BYTE_ONES) << SIDE_SHIFT;
	if (line < puzzle->run.size)
		remove_lost(puzzle, COLUMN, line, lost);
	else
		remove_lost(puzzle, ROW, line - puzzle->run.size, lost);
	return (1);
}
