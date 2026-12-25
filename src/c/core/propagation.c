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
#include "line_support.h"
#include "node_selection.h"
#include "candidates.h"
#include "placement.h"
#include "bit_ops.h"

/*
** The line's layer becomes what line support kept, and the other views follow.
** Always inlined for a fixed view: with a variable one the candidates would
** pass through memory.
*/
static inline __attribute__((always_inline)) void
	remove_unsupported(t_solver_state *puzzle, int view, int layer,
		const t_line_support *result)
{
	t_scan	scan;
	t_u64	lost;

	scan.view = view;
	scan.part = -1;
	while (++scan.part < PART_COUNT)
	{
		lost = puzzle->run.cur_node->parts[scan.part].layers[view][layer]
			& ~result->kept[scan.part];
		while (lost)
		{
			remove_candidate(puzzle, get_candidate(&scan, layer,
					lowest_long_bit(lost)));
			lost &= lost - 1;
		}
	}
}

/* Whether the clues allow a completion; result is set if cells are open. */
static inline __attribute__((always_inline)) int
	check_line(t_solver_state *puzzle, int line,
						t_line_support *result)
{
	int	is_feasible;

	if (!puzzle->run.cur_node->open_cells[line])
	{
		result->is_open = 0;
		result->has_lost = 0;
		is_feasible = is_full_line_valid(puzzle, line);
	}
	else
	{
		work_micro_begin(&puzzle->work, WORK_CONSTRAINT_CHECK_CALL);
		is_feasible = find_line_support(puzzle, line, result);
		work_add(&puzzle->work, WORK_CONSTRAINT_CHECK_CALL, 1);
		work_add(&puzzle->work, WORK_CONSTRAINT_CHECK_CELL, puzzle->run.size);
		work_micro_end(&puzzle->work, WORK_CONSTRAINT_CHECK_CALL);
	}
	if (!is_feasible)
		count_failure(puzzle, line);
	return (is_feasible);
}

/* has_lost is set if some line lost candidates. */
static inline __attribute__((always_inline)) int
	check_lines(t_solver_state *puzzle, t_u64 lines,
						int *has_lost)
{
	t_line_support	result;
	int				line;

	*has_lost = 0;
	while (lines)
	{
		line = lowest_long_bit(lines);
		lines &= lines - 1;
		if (!check_line(puzzle, line, &result))
			return (0);
		if (!result.is_open)
			puzzle->run.cur_node->open_lines &= ~(1ULL << line);
		if (result.has_lost && line < puzzle->run.size)
			remove_unsupported(puzzle, COLUMN, line, &result);
		else if (result.has_lost)
			remove_unsupported(puzzle, ROW, line - puzzle->run.size, &result);
		*has_lost |= result.has_lost;
	}
	return (1);
}

/*
** All touched lines are checked before the singles are placed again: they
** share the search for singles, and touch fewer lines twice.
*/
int	propagate(t_solver_state *puzzle)
{
	t_node_state	*node;
	t_u64			lines;
	int				has_lost;

	node = puzzle->run.cur_node;
	has_lost = 1;
	while (has_lost)
	{
		if (!place_singles(puzzle))
			return (0);
		lines = node->dirty_lines & node->open_lines;
		node->dirty_lines &= ~lines;
		if (!check_lines(puzzle, lines, &has_lost))
			return (0);
	}
	return (1);
}
