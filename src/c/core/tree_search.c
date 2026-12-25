/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   tree_search.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "tree_search.h"
#include "candidates.h"
#include "node_selection.h"
#include "propagation.h"
#include "search_timeout.h"
#include "solution_storage.h"

static t_choice	timed_select_choice(t_solver_state *puzzle)
{
	t_choice	choice;

	work_micro_begin(&puzzle->work, WORK_SELECTION_CALL);
	choice = select_choice(puzzle);
	work_add(&puzzle->work, WORK_SELECTION_CALL, 1);
	work_add(&puzzle->work, WORK_SELECTION_CELL, puzzle->run.size);
	work_micro_end(&puzzle->work, WORK_SELECTION_CALL);
	return (choice);
}

/* A child of the current node in which the choice is placed. */
static int	enter_child(t_solver_state *puzzle, t_choice choice)
{
	puzzle->run.nodes_visited++;
	puzzle->run.cur_node[1] = puzzle->run.cur_node[0];
	puzzle->run.cur_node++;
	queue_single(puzzle, choice.cell, choice.digit);
	if (propagate(puzzle))
		return (1);
	count_failure(puzzle, puzzle->tables.cells[choice.cell].lines[0]);
	count_failure(puzzle, puzzle->tables.cells[choice.cell].lines[1]);
	return (0);
}

/* Back to the parent, whose choice has been searched and is removed. */
static int	leave_child(t_solver_state *puzzle, t_choice choice)
{
	const t_cell	*at;

	puzzle->run.cur_node--;
	puzzle->run.is_invalid = 0;
	puzzle->run.single_count = 0;
	at = &puzzle->tables.cells[choice.cell];
	remove_places(puzzle, at->lines[0], choice.digit, 1 << at->places[0]);
	return (propagate(puzzle));
}

void	tree_search(t_solver_state *puzzle)
{
	int	depth;
	int	is_open;

	depth = 0;
	is_open = 1;
	while (!search_timeout_check(&puzzle->timeout, puzzle->run.nodes_visited,
			&puzzle->stop))
	{
		if (is_open && !puzzle->run.cur_node->unfilled_lines)
		{
			store_solution(puzzle);
			if (solution_limit_reached(puzzle))
				return ;
			is_open = 0;
		}
		if (is_open)
		{
			puzzle->run.choices[depth] = timed_select_choice(puzzle);
			is_open = enter_child(puzzle, puzzle->run.choices[depth++]);
		}
		else if (depth-- == 0)
			return ;
		else
			is_open = leave_child(puzzle, puzzle->run.choices[depth]);
	}
}
