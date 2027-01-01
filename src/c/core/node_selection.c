/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection.c                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "node_selection.h"
#include "grid_bytes.h"
#include "layer_rows.h"
#include "bit_ops.h"

/* The digits of the rows that are not placed are a byte each of the square. */
static inline int
	find_tallest(const t_node_state *node)
{
	t_spots	spots;

	spots = get_unplaced(node, ROW);
	if (spots.border & ((1 << BORDER_SIDE) - 1))
		return (MAX_SIZE - 1);
	return (highest_bit(spots.square) >> 3);
}

/* 2 * places + 1.5 * pairs, rounded up. Both are small. */
static inline __attribute__((always_inline)) t_bytes
	score_counts(t_bytes places, t_bytes pairs)
{
	t_bytes	halves;

	halves = (t_bytes)((t_shorts)(pairs + 1) >> 1) & 0x7f;
	return (places + places + pairs + halves);
}

/*
** The parts of the scores that count places, for each column and each row. The
** places are given as marks and, for the rows, as bits; lines with two of them
** have 255 in pairs.
*/
static inline __attribute__((always_inline)) void
	count_places(const t_part *marks, t_bytes rows, t_bytes last_column,
		t_bytes *scores)
{
	t_bytes	pairs[2];
	t_part	crossed[GRID_PARTS];
	t_u64	columns;
	int		i;

	scores[COLUMN] = count_columns(marks);
	scores[ROW] = count_rows(rows, last_column);
	pairs[COLUMN] = (t_bytes)(scores[COLUMN] == 2);
	pairs[ROW] = (t_bytes)(scores[ROW] == 2);
	columns = get_marks(pairs[COLUMN]) & 0xff;
	rows &= (t_bytes)((t_longs){0} + (t_u64)(columns * BYTE_ONES));
	last_column &= repeat_last(pairs[COLUMN]);
	spread_rows(pairs[ROW], crossed);
	i = -1;
	while (++i < GRID_PARTS)
		crossed[i] &= marks[i];
	scores[COLUMN] = score_counts(scores[COLUMN] + pairs[COLUMN],
			count_columns(crossed));
	scores[ROW] = score_counts(scores[ROW] + pairs[ROW],
			count_rows(rows, last_column));
}

/*
** Adds the other parts of the lines, and scores the marked cells. The signs are
** -1 and 1 for a line with only the first or only the last clue open. Bits and
** bytes after those of the lines do not matter.
*/
static inline __attribute__((always_inline)) void
	score_cells(const t_solver_state *puzzle, int digit, t_bytes *lines,
		t_part *cells)
{
	t_part	scores[GRID_PARTS];
	t_bytes	logs[2];
	t_bytes	signs[2];
	t_u64	open;
	int		i;

	i = -1;
	while (++i < GRID_PARTS)
		scores[i] = cells[i]
			& ((const t_part *)puzzle->run.priors[digit][PRIOR_LINEAR])[i];
	scale_sums(scores, logs);
	i = -1;
	while (++i < 2)
	{
		lines[i] += *(const t_bytes *)puzzle->run.failure_scores[i] - logs[i];
		open = puzzle->run.cur_node->open_clues >> i * puzzle->run.size;
		signs[i] = spread_mask(open) - spread_mask(open >> CLUE_SHIFT);
	}
	spread_scores(lines, signs, scores);
	i = -1;
	while (++i < GRID_PARTS)
		cells[i] &= scores[i] + SCORE_BASE
			+ ((const t_part *)puzzle->run.priors[digit][PRIOR_LOG])[i];
}

t_candidate	select_choice(const t_solver_state *puzzle)
{
	t_part	cells[GRID_PARTS];
	t_bytes	lines[2];
	t_bytes	last_column;
	t_spots	spots;
	int		digit;

	digit = find_tallest(puzzle->run.cur_node);
	spots = get_candidates(puzzle->run.cur_node, DIGIT, digit);
	last_column = spread_mask(get_column(spots, MAX_SIZE - 1));
	lines[ROW] = (t_bytes)(t_longs){spots.square, spots.border & 0xff};
	spread_marks(lines[ROW], spread_mask(get_row(spots, MAX_SIZE - 1)),
		last_column, cells);
	count_places(cells, lines[ROW], last_column, lines);
	score_cells(puzzle, digit, lines, cells);
	return (get_grid_candidate(digit, find_largest(cells)));
}
