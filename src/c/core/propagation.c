/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   propagation.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "propagation.h"
#include "line_check.h"
#include "candidates.h"
#include "layer_rows.h"
#include "bit_ops.h"

/*
** The lines worth a check: they gained a building since the last one, have a
** clue that is not settled, and their tallest building is placed. Before that
** a clue rarely rules out more than it did on the empty line. The rows that
** still need the tallest building are a row of spots seen by columns.
*/
static inline t_u64	get_lines_to_check(const t_solver_state *puzzle)
{
	const t_node_state	*node;
	int					size;
	t_u64				unplaced;

	node = puzzle->run.cur_node;
	size = puzzle->run.size;
	unplaced = (t_u64)get_row(get_unplaced(node, ROW), size - 1)
		| (t_u64)get_row(get_unplaced(node, COLUMN), size - 1) << size;
	return (node->dirty_lines & ~unplaced
		& (node->open_clues | node->open_clues >> CLUE_SHIFT));
}

/* has_lost is set if some line lost candidates. */
static inline int	check_lines(t_solver_state *puzzle, t_u64 lines,
						int *has_lost)
{
	int	line;

	*has_lost = 0;
	while (lines)
	{
		line = lowest_long_bit(lines);
		lines &= lines - 1;
		if (!check_line(puzzle, line, has_lost))
			return (0);
	}
	return (1);
}

/*
** All touched lines are checked before the singles are placed again: they
** share the search for singles, and touch fewer lines twice.
*/
int	propagate(t_solver_state *puzzle)
{
	t_u64	lines;
	int		has_lost;

	has_lost = 1;
	while (has_lost)
	{
		if (!place_singles(puzzle))
			return (0);
		lines = get_lines_to_check(puzzle);
		puzzle->run.cur_node->dirty_lines &= ~lines;
		if (!check_lines(puzzle, lines, &has_lost))
			return (0);
	}
	return (1);
}
