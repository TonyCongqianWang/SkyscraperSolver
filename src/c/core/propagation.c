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
#include "candidates.h"
#include "line_support.h"
#include "bit_ops.h"
#include <limits.h>

static inline void	remove_unsupported(t_solver_state *puzzle, int line,
						const t_u16 *support)
{
	int	removed;
	int	digit;

	digit = -1;
	while (++digit < puzzle->run.size)
	{
		removed = puzzle->run.cur_node->places[line][digit] & ~support[digit];
		if (removed)
			remove_places(puzzle, line, digit, removed);
	}
}

static inline int	equals_support(const t_solver_state *puzzle, int line,
						const t_u16 *support)
{
	int	digit;

	digit = 0;
	while (digit < puzzle->run.size && support[digit]
		== puzzle->run.cur_node->places[line][digit])
		digit++;
	return (digit == puzzle->run.size);
}

/* Whether the clues allow a completion; result is set if cells are open. */
static inline int	check_line(t_solver_state *puzzle, int line,
						t_line_support *result)
{
	int	is_feasible;

	if (!puzzle->run.cur_node->open_cells[line])
	{
		result->is_open = 0;
		result->removed = 0;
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
	puzzle->run.failures[line] += !is_feasible
		&& puzzle->run.failures[line] < USHRT_MAX;
	return (is_feasible);
}

/*
** Line support finds nothing more in a line that holds exactly its support,
** so the singles it created do not make its own line dirty.
*/
static int	prune_line(t_solver_state *puzzle, int line)
{
	t_line_support	result;
	t_node_state	*node;

	if (!check_line(puzzle, line, &result))
		return (0);
	node = puzzle->run.cur_node;
	if (!result.is_open)
		node->open_lines &= ~(1u << line);
	if (!result.removed)
		return (1);
	remove_unsupported(puzzle, line, result.places);
	if (!place_singles(puzzle))
		return (0);
	if (node->dirty_lines >> line & 1
		&& equals_support(puzzle, line, result.places))
		node->dirty_lines &= ~(1u << line);
	return (1);
}

int	propagate(t_solver_state *puzzle)
{
	t_node_state	*node;
	int				line;

	if (!place_singles(puzzle))
		return (0);
	node = puzzle->run.cur_node;
	while (node->dirty_lines & node->open_lines)
	{
		line = lowest_bit(node->dirty_lines & node->open_lines);
		node->dirty_lines &= ~(1u << line);
		if (!prune_line(puzzle, line))
			return (0);
	}
	return (1);
}
