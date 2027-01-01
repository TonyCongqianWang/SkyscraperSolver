/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   cell_priors.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2027/01/01 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2027/01/01 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "node_selection.h"
#include "line_turns.h"

/* Logarithms are added. Numbers are multiplied, and 255 stands for about 1. */
static inline __attribute__((always_inline)) t_bytes
	join_priors(t_bytes a, t_bytes b, int kind)
{
	const t_bytes	none = {0};
	t_shorts		low;
	t_shorts		high;

	if (kind == PRIOR_LOG)
		return (a + b);
	low = (t_shorts)low_units(a, none, BYTES)
		* (t_shorts)low_units(b, none, BYTES);
	high = (t_shorts)high_units(a, none, BYTES)
		* (t_shorts)high_units(b, none, BYTES);
	return (narrow((t_bytes)(low >> 8), (t_bytes)(high >> 8), SHORTS));
}

/* A digit's priors by its column and its row, in the 8 x 8 block. */
static inline __attribute__((always_inline)) void
	join_square(const t_line_priors *const *lines, int digit, int kind,
		t_bytes *grid)
{
	t_bytes	columns[MAX_SIZE - 1];
	t_bytes	rows[MAX_SIZE - 1];
	t_bytes	turned[4];
	int		i;

	i = -1;
	while (++i < MAX_SIZE - 1)
	{
		columns[i] = *(const t_bytes *)lines[i]->at[kind][digit];
		rows[i] = *(const t_bytes *)lines[MAX_SIZE + i]->at[kind][digit];
	}
	turn_lines(columns, turned);
	i = -1;
	while (++i < 4)
		grid[i] = join_priors(turned[i],
				low_units(rows[2 * i], rows[2 * i + 1], LONGS), kind);
}

/* In the last row and the last column of size 9 (t_grid_bytes). */
static inline __attribute__((always_inline)) void
	join_border(const t_line_priors *const *lines, int digit, int kind,
		t_bytes *grid)
{
	t_bytes	columns[MAX_SIZE];
	t_bytes	rows[MAX_SIZE];
	int		i;

	i = -1;
	while (++i < MAX_SIZE)
	{
		columns[i] = *(const t_bytes *)lines[i]->at[kind][digit];
		rows[i] = *(const t_bytes *)lines[MAX_SIZE + i]->at[kind][digit];
	}
	grid[4] = join_priors(rows[MAX_SIZE - 1], turn_last(columns), kind);
	grid[5] = join_priors(columns[MAX_SIZE - 1], turn_last(rows), kind);
}

static inline __attribute__((always_inline)) void
	join_kind(t_solver_state *puzzle, const t_line_priors *const *lines,
		int kind)
{
	t_bytes	*grid;
	int		digit;

	digit = -1;
	while (++digit < puzzle->run.size)
	{
		grid = (t_bytes *)puzzle->run.priors[digit][kind];
		join_square(lines, digit, kind, grid);
		if (puzzle->run.size == MAX_SIZE)
			join_border(lines, digit, kind, grid);
	}
}

/*
** The priors of all digits, as the search needs most of them. Lines beyond a
** smaller size count as lines without clues.
*/
void	init_cell_priors(t_solver_state *puzzle)
{
	const t_line_priors	*lines[MAX_LINE_COUNT];
	int					i;
	int					line;

	i = -1;
	while (++i < MAX_LINE_COUNT)
	{
		lines[i] = &puzzle->tables.priors[0];
		line = i % MAX_SIZE + i / MAX_SIZE * puzzle->run.size;
		if (i % MAX_SIZE < puzzle->run.size)
			lines[i] = &puzzle->tables.priors[puzzle->run.clues[line][0]
				* (MAX_SIZE + 1) + puzzle->run.clues[line][1]];
	}
	join_kind(puzzle, lines, PRIOR_LOG);
	join_kind(puzzle, lines, PRIOR_LINEAR);
}
