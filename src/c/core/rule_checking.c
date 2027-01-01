/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   rule_checking.c                                    :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:36 by towang            #+#    #+#             */
/*   Updated: 2025/01/28 20:55:43 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "rule_checking.h"
#include "byte_vectors.h"
#include "bit_ops.h"
#include <string.h>

/* Buildings seen along the full line from cell from, step cells apart. */
static int	count_visible(const t_solver_state *puzzle, int from, int step)
{
	int	visible;
	int	tallest;
	int	i;

	visible = 0;
	tallest = 0;
	i = -1;
	while (++i < puzzle->run.size)
	{
		if (puzzle->run.given_grid[from + i * step] > tallest)
		{
			tallest = puzzle->run.given_grid[from + i * step];
			visible++;
		}
	}
	return (visible);
}

/* Whether a full line misses one of its clues. */
static int	is_clue_missed(const t_solver_state *puzzle, int line)
{
	const t_u8	*clues;
	int			first;
	int			step;
	int			last;

	clues = puzzle->run.clues[line];
	first = line;
	step = puzzle->run.size;
	if (line >= puzzle->run.size)
	{
		first = (line - puzzle->run.size) * puzzle->run.size;
		step = 1;
	}
	last = first + (puzzle->run.size - 1) * step;
	return ((clues[0] && clues[0] != count_visible(puzzle, first, step))
		|| (clues[1] && clues[1] != count_visible(puzzle, last, -step)));
}

/*
** Bit d of seen[line] is set for each value d of a line; 0 if one repeats. Most
** cells are empty and skipped, as a vector holds more than a row.
*/
static int	collect_values(const t_solver_state *puzzle, int *seen)
{
	t_bytes	row;
	t_u32	given;
	int		line;
	int		value;
	int		x;

	line = puzzle->run.size - 1;
	while (++line < 2 * puzzle->run.size)
	{
		memcpy(&row, puzzle->run.given_grid
			+ (line - puzzle->run.size) * puzzle->run.size, sizeof(row));
		given = ~get_marks((t_bytes)(row == 0)) & ((1 << puzzle->run.size) - 1);
		while (given)
		{
			x = lowest_bit(given);
			value = 1 << row[x];
			if ((seen[line] | seen[x]) & value)
				return (0);
			seen[line] |= value;
			seen[x] |= value;
			given &= given - 1;
		}
	}
	return (1);
}

int	check_rule_violations(const t_solver_state *puzzle)
{
	int	seen[MAX_LINE_COUNT];
	int	line;

	memset(seen, 0, sizeof(seen));
	if (!collect_values(puzzle, seen))
		return (1);
	line = -1;
	while (++line < 2 * puzzle->run.size)
	{
		if (seen[line] == (2 << puzzle->run.size) - 2
			&& is_clue_missed(puzzle, line))
			return (1);
	}
	return (0);
}
