/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   score_rows.c                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "node_selection.h"
#include <limits.h>
#include <string.h>

/* In units of 1 / SCORE_UNIT. */
static inline int	line_weight(const t_solver_state *puzzle, int line,
						int candidates)
{
	return (puzzle->tables.candidate_weight * candidates
		+ puzzle->tables.failure_weight * puzzle->run.failures[line]);
}

void	rate_columns(const t_solver_state *puzzle, t_column_scores *columns)
{
	const t_u16	*places;
	int			candidates;
	int			col;
	int			digit;

	memset(columns, 0, sizeof(*columns));
	col = -1;
	while (++col < puzzle->run.size)
	{
		places = puzzle->run.cur_node->places[col];
		candidates = 0;
		digit = -1;
		while (++digit < puzzle->run.size)
		{
			candidates += puzzle->tables.place_counts[places[digit]];
			columns->squares[digit][col]
				= puzzle->tables.place_squares[places[digit]];
		}
		columns->weights[col] = line_weight(puzzle, col, candidates);
	}
}

/* The lowest sum of squares per cell; NO_CANDIDATE without a candidate. */
static inline void	take_lower(t_u8 *restrict lowest,
						const t_u8 *restrict squares,
						const t_u8 *restrict gaps, t_u8 row_square)
{
	t_u8	sum;
	int		i;

	i = -1;
	while (++i < RATED_CELLS)
	{
		sum = (t_u8)(squares[i] + row_square) | gaps[i];
		if (sum > lowest[i])
			sum = lowest[i];
		lowest[i] = sum;
	}
}

/* A cell without a candidate scores SHRT_MIN. Returns the best score. */
static inline t_s16	score_cells(t_s16 *restrict scores,
						const t_s16 *restrict col_weights,
						const t_u8 *restrict lowest, int row_weight)
{
	t_s16	score;
	t_s16	best;
	int		i;

	i = -1;
	while (++i < RATED_CELLS)
	{
		score = row_weight + col_weights[i] - SCORE_UNIT * lowest[i];
		if (lowest[i] == NO_CANDIDATE)
			score = SHRT_MIN;
		scores[i] = score;
	}
	best = SHRT_MIN;
	i = -1;
	while (++i < RATED_CELLS)
		if (scores[i] > best)
			best = scores[i];
	return (best);
}

/* row->line must be set. */
void	rate_row(const t_solver_state *puzzle, const t_column_scores *columns,
			t_row_scores *row)
{
	const t_u16	*places;
	t_u8		lowest[RATED_CELLS];
	int			candidates;
	int			i;

	places = puzzle->run.cur_node->places[row->line];
	memset(lowest, NO_CANDIDATE, sizeof(lowest));
	candidates = 0;
	i = -1;
	while (++i < puzzle->run.size)
	{
		candidates += puzzle->tables.place_counts[places[i]];
		take_lower(lowest, columns->squares[i], puzzle->tables.place_gaps[
			places[i]], puzzle->tables.place_squares[places[i]]);
	}
	row->best = score_cells(row->scores, columns->weights, lowest,
			line_weight(puzzle, row->line, candidates));
}
