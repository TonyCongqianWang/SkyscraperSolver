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

/* Whether the line repeats a value or is full and misses one of its clues. */
static int	is_line_violated(const t_solver_state *puzzle, int line)
{
	const t_u8				*clues;
	const t_u8				*cells;
	int						seen;
	int						bit;
	int						i;

	clues = puzzle->run.clues[line];
	cells = puzzle->tables.line_cells[line];
	seen = 0;
	i = -1;
	while (++i < puzzle->run.size)
	{
		bit = 1 << puzzle->run.given_grid[cells[i]];
		if (seen & bit & ~1)
			return (1);
		seen |= bit;
	}
	i--;
	return (!(seen & 1)
		&& ((clues[0] && clues[0] != count_visible(puzzle, cells[0],
					(cells[i] - cells[0]) / (i + !i)))
			|| (clues[1] && clues[1] != count_visible(puzzle,
					cells[i], (cells[0] - cells[i]) / (i + !i)))));
}

int	check_rule_violations(const t_solver_state *puzzle)
{
	int	line;

	line = -1;
	while (++line < 2 * puzzle->run.size)
		if (is_line_violated(puzzle, line))
			return (1);
	return (0);
}
