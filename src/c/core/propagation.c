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

static inline void	remove_unsupported(t_solver_state *puzzle, int line,
						const int *support)
{
	int	removed;
	int	cell;
	int	i;

	i = -1;
	while (++i < puzzle->run.size)
	{
		cell = puzzle->tables.line_cells[line][i];
		removed = puzzle->run.cur_node->cells[cell] & ~support[i];
		if (removed)
			remove_digits(puzzle, cell, removed);
	}
}

static inline int	equals_support(const t_solver_state *puzzle, int line,
						const int *support)
{
	int	i;

	i = 0;
	while (i < puzzle->run.size && support[i]
		== puzzle->run.cur_node->cells[puzzle->tables.line_cells[line][i]])
		i++;
	return (i == puzzle->run.size);
}

static int	count_failure(t_solver_state *puzzle, int line)
{
	if (puzzle->run.failures[line] < puzzle->tables.failure_limit)
		puzzle->run.failures[line]++;
	return (0);
}

/*
** Line support finds nothing more in a line that holds exactly its support,
** so the singles it created do not make its own line dirty.
*/
static int	prune_line(t_solver_state *puzzle, int line)
{
	t_line_support	result;
	t_node_state	*node;
	int				is_feasible;

	work_micro_begin(&puzzle->work, WORK_CONSTRAINT_CHECK_CALL);
	is_feasible = find_line_support(puzzle, line, &result);
	work_add(&puzzle->work, WORK_CONSTRAINT_CHECK_CALL, 1);
	work_add(&puzzle->work, WORK_CONSTRAINT_CHECK_CELL, puzzle->run.size);
	work_micro_end(&puzzle->work, WORK_CONSTRAINT_CHECK_CALL);
	if (!is_feasible)
		return (count_failure(puzzle, line));
	node = puzzle->run.cur_node;
	if (!result.is_open)
		node->open_lines &= ~(1u << line);
	remove_unsupported(puzzle, line, result.support);
	if (!place_singles(puzzle))
		return (0);
	if (node->dirty_lines >> line & 1
		&& equals_support(puzzle, line, result.support))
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
